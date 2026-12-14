"""Inch-based external turning and offline motion data for Mach3 Turn."""
from dataclasses import dataclass, field
from hashlib import sha256
from math import ceil, hypot, isfinite, radians, tan

from cnc_lathe.curves import Bezier, Curve


OPERATIONS = ("External roughing", "External finishing", "Facing", "Grooving", "Threading")
TOOL_TYPES = ("External turning", "Facing", "Grooving", "External threading", "Custom")
ORIENTATIONS = ("Toward −Z", "Toward +Z", "Bidirectional")
DIRECTIONS = ("Toward −Z", "Toward +Z")


@dataclass(frozen=True)
class Setup:
    z_zero: float = 0
    radius_zero: float = 0
    z_min: float = -24
    z_max: float = 24
    x_min: float = 0
    x_max: float = 4
    clearance: float = 1.5
    confirmed: bool = False


@dataclass(frozen=True)
class Stock:
    diameter: float = 2.5
    length: float = 24
    start: float = -12
    chuck: float = .5
    tail: float = .5

    @property
    def end(self):
        return self.start + self.length

    @property
    def radius(self):
        return self.diameter/2

    @property
    def fixtures(self):
        return ((self.start, self.start+self.chuck), (self.end-self.tail, self.end))


@dataclass(frozen=True)
class Tool:
    name: str = "External turning tool"
    number: int = 1
    kind: str = TOOL_TYPES[0]
    nose: float = .015
    width: float = .125
    orientation: str = ORIENTATIONS[2]
    z_offset: float = 0
    x_offset: float = 0
    rear_clearance: float = .05
    feed: float = 4
    plunge: float = 3
    depth: float = .125
    insert: str = "Round nose"
    edge_height: float = .125


@dataclass(frozen=True)
class Operation:
    name: str
    kind: str
    enabled: bool = True
    tool: int = 1
    direction: str = DIRECTIONS[0]
    feed: float = 4
    plunge: float = 3
    depth: float = .125
    allowance: float = .025
    tolerance: float = .001
    feed_clearance: float = .05
    lead: float = .05
    compensate: bool = True
    face_z: float = 0
    face_radius: float = 0
    profile: tuple[int, ...] = ()
    profile_stamp: str = ""
    trace_recesses: bool = False
    strict_recess: bool = False
    rough_cleanup: bool = False
    groove_center: float = 0
    groove_width: float = 0
    groove_radius: float = .25
    thread_start: float = 0
    thread_end: float = -1
    thread_crest: float = .5
    thread_depth: float = .03
    thread_pitch: float = 0
    thread_infeed: float = 0
    thread_spring: int = 0
    thread_rpm: float = 0

    def __post_init__(self):
        object.__setattr__(self, "profile", tuple(self.profile))


@dataclass(frozen=True)
class Machining:
    setup: Setup = field(default_factory=Setup)
    stock: Stock = field(default_factory=Stock)
    tools: tuple[Tool, ...] = field(default_factory=lambda: (Tool(),))
    operations: tuple[Operation, ...] = ()

    @classmethod
    def load(cls, data):
        return cls(Setup(**data["setup"]), Stock(**data["stock"]),
                   tuple(Tool(**item) for item in data["tools"]),
                   tuple(Operation(**item) for item in data["operations"]))


@dataclass(frozen=True)
class Motion:
    start: tuple[float, float]
    end: tuple[float, float]
    kind: str
    pass_number: int
    feed: float | None = None
    pitch: float | None = None


@dataclass(frozen=True)
class Toolpath:
    operation: str
    tool: Tool
    profile: tuple
    motions: tuple[Motion, ...]
    warnings: tuple[str, ...]
    kind: str = ""
    tolerance: float = .001
    thread_crest: float | None = None


def profile_stamp(lines, indices):
    from cnc_lathe.project import Line

    if not indices or any(type(index) is not int or not 0 <= index < len(lines) for index in indices):
        raise ValueError("Select one open external profile in Drawing.")
    geometry = []
    for index in indices:
        entity = lines[index]
        if type(entity) is Line:
            geometry.append(("line", entity.z1, entity.x1, entity.z2, entity.x2))
        elif isinstance(entity, Curve):
            geometry.append(("arc", entity.z1, entity.x1, entity.major, entity.minor,
                             entity.rotation, entity.start, entity.sweep))
        elif isinstance(entity, Bezier):
            geometry.append(("bezier", entity.points))
        else:
            raise ValueError("Only lines, arcs, ellipses and Bézier segments can define a profile.")
    # Repr differs for integer and float coordinates after editing or import. Hash a canonical numeric representation.
    def canonical(value):
        if isinstance(value, (tuple, list)):
            return tuple(map(canonical, value))
        return float(value) if type(value) in (int, float) else value

    return sha256(repr(canonical(geometry)).encode()).hexdigest()


def sample_entity(entity, tolerance):
    if isinstance(entity, Curve):
        from math import radians, sqrt
        # A bound on the second derivative in angle bounds linear-chord deviation.
        count = max(1, ceil(abs(radians(entity.sweep))*sqrt(max(entity.major, entity.minor)/(8*tolerance))))
        if count > 10000:
            raise ValueError("Arc requires too many points at the selected tolerance.")
        return [entity.point(entity.start + entity.sweep*i/count) for i in range(count+1)]
    if isinstance(entity, Bezier):
        from cnc_lathe.region import sample
        return list(sample(entity, tolerance).coords)
    return [(entity.z1, entity.x1), (entity.z2, entity.x2)]


def ordered_profile(project, operation):
    setup = project.machining.setup
    if profile_stamp(project.lines, operation.profile) != operation.profile_stamp:
        raise ValueError("The referenced drawing profile changed. Select it again in Drawing and use Replace Profile.")
    tolerance = operation.tolerance
    join = min(1e-6, tolerance/10)
    paths = []
    if len(operation.profile) > 2500 or len(set(operation.profile)) != len(operation.profile):
        raise ValueError("Choose at most 2,500 distinct profile entities.")
    point_count = 0
    for index in operation.profile:
        vertices = []
        for x, y in sample_entity(project.lines[index], tolerance/4):
            z, radial = project.machine.machining_coordinates(x, y)
            vertices.append((z-setup.z_zero, radial-setup.radius_zero))
        if hypot(vertices[0][0]-vertices[-1][0], vertices[0][1]-vertices[-1][1]) <= join:
            raise ValueError("A closed or degenerate element cannot define external turning.")
        point_count += len(vertices)
        if point_count > 100000:
            raise ValueError("The profile exceeds the point limit. Increase chord tolerance.")
        paths.append(vertices)

    def matches(a, b):
        return hypot(a[0]-b[0], a[1]-b[1]) <= join

    endpoints = [(i, side) for i, path in enumerate(paths) for side in (0, -1)
                 if not any(matches(path[side], other[end]) for j, other in enumerate(paths)
                            if j != i for end in (0, -1))]
    if len(endpoints) != 2:
        raise ValueError("Select a single continuous, open profile without overlapping or branched endpoints.")
    i, side = min(endpoints, key=lambda end: paths[end[0]][end[1]])
    chain = paths.pop(i)[::1 if side == 0 else -1]
    while paths:
        following = [(i, side) for i, path in enumerate(paths) for side in (0, -1)
                     if matches(chain[-1], path[side])]
        if len(following) != 1:
            raise ValueError("The profile contains a gap or branch.")
        i, side = following[0]
        chain.extend(paths.pop(i)[::1 if side == 0 else -1][1:])
    if chain[-1][0]-chain[0][0] < tolerance:
        raise ValueError("Select a profile spanning a positive axial length.")
    if max(z for z, _ in chain) > chain[-1][0]+join or min(z for z, _ in chain) < chain[0][0]-join:
        raise ValueError("The profile folds behind an axial endpoint.")
    from shapely.geometry import LineString
    if not LineString(chain).is_simple:
        raise ValueError("The profile overlaps or crosses itself.")
    return tuple(chain)


def stock_bounds(stock):
    numbers = (stock.diameter, stock.length, stock.start, stock.chuck, stock.tail, stock.end)
    if (not all(isfinite(value) for value in numbers) or min(stock.diameter, stock.length) <= 0 or
            min(stock.chuck, stock.tail) < 0 or stock.chuck+stock.tail >= stock.length):
        raise ValueError("Stock needs positive dimensions and a usable span between the fixtures.")
    return stock.start+stock.chuck, stock.end-stock.tail


def validate_tool(tool):
    numbers = (tool.nose, tool.width, tool.rear_clearance, tool.z_offset, tool.x_offset,
               tool.feed, tool.plunge, tool.depth, tool.edge_height)
    if (not tool.name.strip() or tool.number < 1 or tool.kind not in TOOL_TYPES or tool.orientation not in ORIENTATIONS
            or not all(isfinite(value) for value in numbers)
            or min(tool.width, tool.feed, tool.plunge, tool.depth, tool.edge_height) <= 0
            or min(tool.nose, tool.rear_clearance) < 0 or tool.nose*2 > tool.width):
        raise ValueError("Enter a valid tool number, geometry, orientation, and default machining values.")


def upper_envelope(points, domain):
    """Sweep a simple piecewise-linear boundary and retain the radially accessible side."""
    from collections import defaultdict

    left, right = domain
    begins, ends = defaultdict(list), defaultdict(list)
    events = {left, right}
    for index, (a, b) in enumerate(zip(points, points[1:])):
        (za, ra), (zb, rb) = sorted((a, b))
        if zb-za <= 1e-11 or zb <= left or za >= right:
            continue
        lo, hi = max(left, za), min(right, zb)
        slope = (rb-ra)/(zb-za)
        begins[lo].append((index, za, ra, slope))
        ends[hi].append(index)
        events.update((lo, hi))
    stops = sorted(events)
    active = {}
    output = []
    for lo, hi in zip(stops, stops[1:]):
        for index in ends[lo]:
            del active[index]
        for index, za, ra, slope in begins[lo]:
            active[index] = (za, ra, slope)
        if not active:
            raise ValueError("The external envelope is discontinuous.")
        mid = (lo+hi)/2
        z, r, slope = max(active.values(), key=lambda line: line[1]+(mid-line[0])*line[2])
        for point in ((lo, r+(lo-z)*slope), (hi, r+(hi-z)*slope)):
            if not output or hypot(point[0]-output[-1][0], point[1]-output[-1][1]) > 1e-10:
                output.append(point)
    return tuple(output)


def part_section(profile, margin):
    from shapely import make_valid
    from shapely.geometry import Polygon

    left, right = profile[0][0], profile[-1][0]
    bottom = min(r for _, r in profile)-max(1, margin*4)
    return make_valid(Polygon([*profile, (right, bottom), (left, bottom)]))


def path_envelope(profile, offset, tolerance, trace=False):
    if offset == 0:
        if trace:
            return profile
        radial = upper_envelope(profile, (profile[0][0], profile[-1][0]))
        return tuple(dict.fromkeys((profile[0], *radial, profile[-1])))
    from math import acos, pi
    left, right = profile[0][0], profile[-1][0]
    part = part_section(profile, offset)
    resolution = max(8, ceil(pi/(4*acos(max(0, 1-tolerance/(4*offset)))))) if tolerance < 4*offset else 8
    if resolution > 1024:
        raise ValueError("Increase tolerance for the selected nose offset.")
    shape = part.buffer(offset+tolerance/4, quad_segs=resolution)
    if shape.geom_type != "Polygon":
        raise ValueError("The tool-center envelope did not form one connected contour.")
    outline = list(shape.exterior.coords)
    if trace:
        from shapely.geometry import LineString, Point
        from shapely.ops import substring

        # The exterior ring has two routes between the exposed shoulders.
        # Select the route above the artificial base, retaining axial reversals.
        ring = LineString(outline)
        targets = [shape.boundary.interpolate(shape.boundary.project(Point(z, r+offset+tolerance/4)))
                   for z, r in (profile[0], profile[-1])]
        a, b = sorted(ring.project(point) for point in targets)
        if b-a <= tolerance:
            raise ValueError("The compensated recess contour collapses at the selected tolerance.")
        direct = list(substring(ring, a, b).coords)
        wrap = list(substring(ring, b, ring.length).coords) + list(substring(ring, 0, a).coords)[1:]
        route = max((direct, wrap), key=lambda points: min(r for _, r in points))
        return tuple(route if route[0][0] < route[-1][0] else reversed(route))
    center_left = left-(offset+tolerance/4) if profile[0][1] > profile[1][1] else left
    center_right = right+(offset+tolerance/4) if profile[-1][1] > profile[-2][1] else right
    return upper_envelope(outline, (center_left, center_right))


def rough_sections(profile, depth):
    """Clip a horizontal roughing level to the accessible material above the envelope."""
    chain = []
    for a, b in zip(profile, profile[1:]):
        za, ra = a
        zb, rb = b
        if zb-za <= 1e-10:
            if ra > depth or rb > depth:
                if len(chain) >= 2:
                    yield tuple(chain)
                chain = []
            continue
        if min(ra, rb) >= depth:
            if len(chain) >= 2:
                yield tuple(chain)
            chain = []
            continue
        start, stop = za, zb
        if ra > depth:
            start = za+(zb-za)*(depth-ra)/(rb-ra)
        if rb > depth:
            stop = za+(zb-za)*(depth-ra)/(rb-ra)
        if not chain or abs(chain[-1][0]-start) > 1e-9:
            if len(chain) >= 2:
                yield tuple(chain)
            chain = [(start, depth)]
        if stop > chain[-1][0]+1e-10:
            chain.append((stop, depth))
        if rb >= depth:
            if len(chain) >= 2:
                yield tuple(chain)
            chain = []
    if len(chain) >= 2:
        yield tuple(chain)


def generate(project, operation):
    config = project.machining
    setup, stock = config.setup, config.stock
    if operation.kind == "Threading" and operation.thread_pitch == 0:
        raise ValueError("Enter thread pitch for offline preview. Output remains restricted pending spindle synchronization.")
    if operation.kind == "Grooving" and operation.groove_width == 0:
        raise ValueError("Grooving settings need a positive width to generate a preview (zero width is not implemented as a cut).")
    if operation.kind not in OPERATIONS or operation.direction not in DIRECTIONS:
        raise ValueError("Unknown operation or cutting direction.")
    if project.machine.axial_axis == "unconfirmed" and (operation.profile or operation.kind in OPERATIONS[:2]):
        raise ValueError("Select an explicit CAD axial mapping in Machine Setup.")
    tool = next((tool for tool in config.tools if tool.number == operation.tool), None)
    if tool is None:
        raise ValueError("The selected tool number is missing from the tool library.")
    validate_tool(tool)
    supported = ("Facing", "External turning", "Custom") if operation.kind == "Facing" else ("External turning", "Custom")
    if operation.kind in OPERATIONS[3:]:
        supported = (("Grooving", "Custom") if operation.kind == "Grooving" else ("External threading", "Custom"))
    if tool.kind not in supported:
        raise ValueError("Select a tool suitable for this operation.")
    if tool.orientation not in (operation.direction, "Bidirectional"):
        raise ValueError("Tool orientation does not support the cutting direction.")
    values = (operation.feed, operation.plunge, operation.depth, operation.tolerance, operation.feed_clearance,
              operation.allowance, operation.lead, operation.face_z, operation.face_radius,
              setup.z_min, setup.z_max, setup.x_min, setup.x_max, setup.clearance, setup.z_zero, setup.radius_zero)
    if (not all(isfinite(value) for value in values) or min(values[:5]) <= 0 or
            min(operation.allowance, operation.lead, operation.face_radius) < 0 or
            setup.z_min >= setup.z_max or setup.x_min >= setup.x_max):
        raise ValueError("Enter finite machining values, positive feeds, depth, tolerance and clearance, and ordered travel limits.")
    left, right = stock_bounds(stock)
    if tool.insert not in ("Round nose", "Square grooving", "V threading"):
        raise ValueError("Select a supported cutting insert.")
    nose = tool.nose if operation.compensate and operation.kind not in OPERATIONS[3:] else 0
    if setup.clearance < stock.radius+nose+operation.feed_clearance:
        raise ValueError("Rapid clearance must exceed the stock radius, nose offset and feed clearance.")
    warnings = ["Offline geometry preview. Spindle speed and tool changes are manual."]
    if not setup.confirmed or project.machine.x_mode == "unconfirmed":
        warnings.append("Machine setup or controller X programming mode remains unconfirmed.")
    if not operation.compensate:
        warnings.append("Tool-nose compensation is off.")
    radius = stock.radius
    profile = ordered_profile(project, operation) if operation.profile else ()
    if not profile and operation.kind in OPERATIONS[:2]:
        raise ValueError("Select a drawing profile and assign it to this operation.")
    if profile and not operation.trace_recesses and any(b[0] < a[0]-1e-8 for a, b in zip(profile, profile[1:])):
        warnings.append("The profile has reverse shoulders. The radially accessible envelope leaves hidden material for a separately verified operation.")
    if operation.kind == "External finishing":
        warnings.append("Verify prior stock removal before using the finishing pass.")
        if operation.trace_recesses:
            warnings.append("Recess tracing follows the compensated boundary. Inspect insert support and residual material in Simulation.")
    if profile and (min(r for _, r in profile) < 0 or max(r for _, r in profile) > radius+operation.tolerance or
                    profile[0][0] < left or profile[-1][0] > right):
        raise ValueError("The finished profile lies outside the usable stock.")
    motions = []

    def verify(point):
        z, x = point
        if not (setup.z_min <= z+tool.z_offset <= setup.z_max
                and setup.x_min <= x+tool.x_offset <= setup.x_max):
            raise ValueError("A motion exceeds the configured axis travel with tool offsets.")
        protection = max(tool.width/2, tool.rear_clearance, nose)
        if (z-protection <= left and stock.chuck > 0) or (z+protection >= right and stock.tail > 0):
            raise ValueError("A motion or tool envelope enters a workholding exclusion zone.")

    reverse = operation.direction == DIRECTIONS[0]

    def add_pass(points, number, axial_lead=True, pitch=None, thread_feed=None):
        points = tuple(points)
        if len(points) < 2:
            return
        start, end = points[0], points[-1]
        lead_z = start[0] + (operation.lead if reverse else -operation.lead) if axial_lead else start[0]
        departure_z = end[0] + (-operation.lead if reverse else operation.lead) if axial_lead else end[0]
        safe_in, safe_out = (lead_z, setup.clearance), (departure_z, setup.clearance)
        level = radius+nose+operation.feed_clearance
        approach = (start[0], level)
        retract = (end[0], level)

        def add(a, b, kind, feed=None):
            verify(a)
            verify(b)
            if a != b:
                motions.append(Motion(a, b, kind, number, feed, pitch if kind == "Thread" else None))
                if len(motions) > 200000:
                    raise ValueError("Toolpath exceeds the motion limit. Adjust tolerance or depth.")

        if motions:
            add(motions[-1].end, safe_in, "Rapid")
        add(safe_in, (start[0], setup.clearance), "Rapid")
        add((start[0], setup.clearance), approach, "Rapid")
        add(approach, start, "Approach", operation.plunge)
        for a, b in zip(points, points[1:]):
            add(a, b, "Thread" if pitch else "Cut", thread_feed if pitch else operation.feed)
        add(end, retract, "Retract", operation.plunge)
        add(retract, (end[0], setup.clearance), "Rapid")
        add((end[0], setup.clearance), safe_out, "Rapid")

    if operation.kind == "Grooving":
        z, width, root = operation.groove_center, operation.groove_width, operation.groove_radius
        if (not all(isfinite(v) for v in (z, width, root)) or width < tool.width
                or not 0 <= root < radius or not left <= z-width/2 < z+width/2 <= right):
            raise ValueError("Groove width must fit the insert and usable stock. Root radius must be below stock radius.")
        count = ceil((radius-root)/operation.depth)
        lanes = ceil((width-tool.width)/tool.width)
        if count*(lanes+1) > 2000:
            raise ValueError("Groove requires more than 2,000 plunge passes.")
        first, last = z-(width-tool.width)/2, z+(width-tool.width)/2
        centers = [first + (last-first)*i/max(1, lanes) for i in range(lanes+1)]
        if reverse:
            centers.reverse()
        for layer in range(count):
            level = max(root, radius-(layer+1)*operation.depth)
            previous = radius-layer*operation.depth
            for i, center in enumerate(centers):
                add_pass(((center, previous), (center, level)), layer*(lanes+1)+i+1, False)
    elif operation.kind == "Threading":
        start, end, crest, total, pitch, angle, rpm = (
            operation.thread_start, operation.thread_end, operation.thread_crest, operation.thread_depth,
            operation.thread_pitch, operation.thread_infeed, operation.thread_rpm)
        spring = operation.thread_spring
        if (not all(isfinite(v) for v in (start, end, crest, total, pitch, angle, rpm))
                or not left <= min(start, end) < max(start, end) <= right
                or not 0 < total < crest <= radius or pitch <= 0 or not 0 <= angle <= 45
                or rpm < 0 or not 0 <= spring <= 100 or (start > end) != reverse):
            raise ValueError("Check thread endpoints, cut direction, crest, depth, pitch, infeed angle and spring passes.")
        count = ceil((total/operation.depth)**2)
        if abs(end-start)/pitch > 5000:
            raise ValueError("Thread section exceeds 5,000 pitches.")
        if count+spring > 2000:
            raise ValueError("Thread requires more than 2,000 preview passes.")
        warnings.append("Threading is an offline axial pass preview. Spindle synchronization and export remain restricted.")
        for i in range(1, count+spring+1):
            depth = min(total, operation.depth*min(i, count)**.5)
            flank = (total-depth)*tan(radians(angle)) * (1 if reverse else -1)
            add_pass(((start+flank, crest-depth), (end+flank, crest-depth)),
                     i, True, pitch, pitch*rpm if rpm else None)
    elif operation.kind == "Facing":
        protection = max(tool.width/2, tool.rear_clearance, nose)
        initial = (right-protection-nose-operation.tolerance if reverse and stock.tail else
                   left+protection+nose+operation.tolerance if not reverse and stock.chuck else
                   stock.end if reverse else stock.start)
        target = operation.face_z
        span = initial-target if reverse else target-initial
        if span < 0 or not left <= target <= right or operation.face_radius >= radius:
            raise ValueError("Facing target and remaining radius must lie inside usable stock.")
        if profile and (target < profile[-1][0]-operation.tolerance if reverse else target > profile[0][0]+operation.tolerance):
            raise ValueError("The facing plane would remove part of the selected profile.")
        count = max(1, ceil(span/operation.depth))
        if count > 2000:
            raise ValueError("Facing requires more than 2,000 passes.")
        for number in range(1, count+1):
            z = initial+(target-initial)*number/count+(nose if reverse else -nose)
            add_pass(((z, radius+nose), (z, operation.face_radius)), number, False)
    elif operation.kind == "External finishing":
        contour = path_envelope(profile, nose, operation.tolerance, operation.trace_recesses)
        if len(contour) < 2:
            raise ValueError("No accessible finishing contour.")
        add_pass(contour[::-1] if reverse else contour, 1)
    else:
        contour = path_envelope(profile, nose+operation.allowance, operation.tolerance)
        floor = min(r for _, r in contour)
        top = radius+nose
        count = max(0, ceil((top-floor)/operation.depth))
        if count > 2000:
            raise ValueError("Roughing requires more than 2,000 radial levels.")
        number = 0
        for level_number in range(1, count+1):
            level = max(floor+min(operation.tolerance, (top-floor)/2), top-level_number*operation.depth)
            sections = list(rough_sections(contour, level))
            for section in reversed(sections) if reverse else sections:
                number += 1
                add_pass(section[::-1] if reverse else section, number)
        if operation.rough_cleanup and count:
            add_pass(contour[::-1] if reverse else contour, number+1)
    cuts = [motion for motion in motions if motion.kind in ("Cut", "Thread")]
    if not cuts:
        raise ValueError("No cutting motion remains at these stock and operation settings.")
    required_offset = nose+(operation.allowance if operation.kind == OPERATIONS[0] else 0)
    if profile and required_offset > operation.tolerance:
        from shapely.geometry import MultiLineString

        engaged = MultiLineString([(m.start, m.end) for m in motions if m.kind != "Rapid"])
        if part_section(profile, required_offset).distance(engaged) < required_offset-operation.tolerance:
            raise ValueError("A feed motion fails the part or finishing allowance clearance check.")
    if profile and operation.kind == "Grooving":
        from shapely.geometry import box

        groove = box(z-width/2, root, z+width/2, radius)
        if part_section(profile, 0).intersection(groove).area > operation.tolerance**2:
            raise ValueError("The groove would overcut the selected CAD profile.")
    result = Toolpath(operation.name, tool, profile, tuple(motions), tuple(warnings), operation.kind, operation.tolerance,
                      operation.thread_crest if operation.kind == "Threading" else None)
    if profile and operation.kind == "External finishing" and operation.trace_recesses:
        from dataclasses import replace
        from cnc_lathe.stock_simulation import recess_preflight

        insert, support = recess_preflight(result)
        if max(insert, support) > operation.tolerance**2:
            message = (f"Recess accessibility check found {insert:.6f} in² insert overlap and "
                       f"{support:.6f} in² support overlap with finished CAD.")
            if operation.strict_recess:
                raise ValueError(message)
            result = replace(result, warnings=(*result.warnings, message))
    return result
