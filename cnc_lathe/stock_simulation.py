"""Sequential sectional stock verification from calculated motion segments."""
from dataclasses import dataclass
from math import ceil

from shapely import GeometryCollection
from shapely.geometry import LineString, MultiPoint, Polygon, box
from shapely.ops import unary_union

from cnc_lathe.machining import part_section


@dataclass(frozen=True)
class Event:
    operation: int
    index: int
    path: object
    motion: object


@dataclass(frozen=True)
class Diagnostic:
    event: int
    message: str


def cutter_sweep(event, fraction=1):
    motion, tool = event.motion, event.path.tool
    a = motion.start
    b = tuple(v+(w-v)*fraction for v, w in zip(a, motion.end))
    if event.path.kind == "Grooving" or tool.insert == "Square grooving":
        half = tool.width/2
        return MultiPoint([(z+tip, x+rise) for z, x in (a, b)
                           for tip in (-half, half) for rise in (0, tool.nose*2+.00001)]).convex_hull
    nose = max(tool.nose, event.path.tolerance/4)
    if motion.kind in ("Cut", "Approach") and event.path.kind != "Threading":
        edge = MultiPoint([(z, x+height) for z, x in (a, b)
                           for height in (0, tool.edge_height)]).convex_hull
        return edge.buffer(nose, quad_segs=16)
    return LineString((a, b)).buffer(nose, quad_segs=16)


def support_sweep(event):
    motion, tool = event.motion, event.path.tool
    if tool.rear_clearance <= 0 or motion.kind == "Thread":
        return GeometryCollection()
    lift = max(tool.nose + tool.edge_height, event.path.tolerance)
    return MultiPoint([(z+offset, x+lift+height) for z, x in (motion.start, motion.end)
                       for offset in (-tool.rear_clearance, tool.rear_clearance)
                       for height in (0, max(tool.width/2, lift))]).convex_hull


def recess_preflight(path):
    """Find cumulative insert and support incursions into finished CAD."""
    protected = part_section(path.profile, 0)
    tool_hits, support_hits = [], []
    for i, motion in enumerate(path.motions):
        if motion.kind in ("Cut", "Approach", "Retract"):
            event = Event(0, i, path, motion)
            if motion.kind != "Retract":
                tool_hits.append(protected.intersection(cutter_sweep(event)))
            support = support_sweep(event)
            if not support.is_empty:
                support_hits.append(protected.intersection(support))
    return unary_union(tool_hits).area, unary_union(support_hits).area


def thread_section(event, stock, fraction):
    """Longitudinal section of an ideal single-start V thread."""
    motion = event.motion
    z0, root = motion.start
    z1 = z0+(motion.end[0]-z0)*fraction
    lo, hi = sorted((z0, z1))
    pitch = motion.pitch
    if hi-lo <= 1e-10:
        return GeometryCollection()
    count = ceil(abs(z0-motion.end[0])/pitch)
    direction = 1 if motion.end[0] > z0 else -1
    crest = event.path.thread_crest
    tooth_half = min(pitch*.48, max(0, crest-root)*.577350269)
    teeth = (Polygon([(z-tooth_half, crest), (z, root), (z+tooth_half, crest)])
             for i in range(count+1) for z in (z0+direction*i*pitch,))
    shape = unary_union([box(lo, crest, hi, stock.radius), *teeth])
    return shape.intersection(box(lo, 0, hi, stock.radius))


class StockSimulation:
    def __init__(self, config, paths):
        self.config = config
        self.events = tuple(Event(op, i, path, motion) for op, path in paths.items()
                            for i, motion in enumerate(path.motions))
        stock = config.stock
        self.original = box(stock.start, 0, stock.end, stock.radius)
        profiles = {path.profile for path in paths.values() if path.profile}
        self.target = unary_union([part_section(profile, 0) for profile in profiles]).intersection(self.original)
        self.checkpoints = {0: self.original}
        self.frame = 0
        self.remaining = self.original
        self.diagnostics = []
        self.scanned = 0
        self.operation_stock = {}

    def apply(self, remaining, event, index, fraction=1, record=False):
        stock, setup = self.config.stock, self.config.setup
        motion, tool = event.motion, event.path.tool
        tolerance = event.path.tolerance
        threshold = tolerance*tolerance
        sweep = thread_section(event, stock, fraction) if motion.kind == "Thread" else cutter_sweep(event, fraction)
        cutting = motion.kind in ("Cut", "Thread", "Approach") and not (event.path.kind == "Threading" and motion.kind == "Approach")
        contact = remaining.intersection(sweep)
        if record:
            def log(message):
                self.diagnostics.append(Diagnostic(index, message))

            if motion.kind in ("Rapid", "Retract") and contact.area > threshold:
                log(f"{motion.kind} intersects remaining material ({contact.area:.5g} in²).")
            if cutting and not self.target.is_empty and self.target.intersection(contact).area > threshold:
                log("Cut intersects the protected finished section.")
            elif motion.kind == "Approach" and contact.area > threshold:
                log("Feed approach engages stock.")
            axial = max(tool.width/2, tool.nose, tool.rear_clearance)
            min_z = min(motion.start[0], motion.end[0])
            max_z = max(motion.start[0], motion.end[0])
            if ((stock.chuck and min_z-axial <= stock.start+stock.chuck)
                    or (stock.tail and max_z+axial >= stock.end-stock.tail)):
                log("Tool envelope reaches a workholding exclusion.")
            if any(not (setup.z_min <= z+tool.z_offset <= setup.z_max and setup.x_min <= r+tool.x_offset <= setup.x_max)
                   for z, r in (motion.start, motion.end)):
                log("Travel limit exceeded with tool offsets.")
            support = support_sweep(event)
            if not support.is_empty:
                overlap = remaining.difference(sweep).intersection(support).area
                if overlap > threshold:
                    log(f"Estimated insert support overlaps remaining stock ({overlap:.5g} in²).")
        return remaining.difference(sweep) if cutting else remaining

    def seek(self, frame):
        frame = min(max(0, frame), len(self.events))
        if frame < self.frame:
            self.frame = max(index for index in self.checkpoints if index <= frame)
            self.remaining = self.checkpoints[self.frame]
        while self.frame < frame:
            index = self.frame
            event = self.events[index]
            self.remaining = self.apply(self.remaining, event, index, record=index >= self.scanned)
            self.frame += 1
            self.scanned = max(self.scanned, self.frame)
            if self.frame == len(self.events) or self.events[self.frame].operation != event.operation:
                self.operation_stock[event.operation] = self.remaining
            if self.frame % 50 == 0:
                self.checkpoints[self.frame] = self.remaining
        return self.remaining

    def interim(self, fraction):
        if self.frame >= len(self.events) or fraction <= 0:
            return self.remaining
        return self.apply(self.remaining, self.events[self.frame], self.frame, fraction=fraction)
