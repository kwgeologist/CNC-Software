"""Numerical CAD operations shared by drawing commands."""
from dataclasses import replace
from math import cos, isfinite, radians, sin

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.project import Dimension, Line
from cnc_lathe.reference_image import ReferenceImage
from cnc_lathe.lettering import Lettering


def bounds(entity):
    if isinstance(entity, (Curve, Bezier, ReferenceImage, Lettering)):
        return entity.bounds
    return (min(entity.z1, entity.z2), min(entity.x1, entity.x2),
            max(entity.z1, entity.z2), max(entity.x1, entity.x2))


def move(entity, dx, dy):
    if isinstance(entity, (Curve, ReferenceImage, Lettering)):
        return entity.move(dx, dy)
    if isinstance(entity, Bezier):
        return entity.transform(lambda x, y: (x + dx, y + dy))
    vertex = {"vertex": (entity.vertex[0]+dx, entity.vertex[1]+dy)} if isinstance(entity, Dimension) and entity.vertex else {}
    return replace(entity, z1=entity.z1 + dx, x1=entity.x1 + dy, z2=entity.z2 + dx, x2=entity.x2 + dy, **vertex)


def rotate(entity, degrees):
    if isinstance(entity, (Curve, ReferenceImage, Lettering)):
        return entity.rotate(degrees)
    angle = radians(degrees)
    c, s = cos(angle), sin(angle)
    if isinstance(entity, Bezier):
        return entity.transform(lambda x, y: (x*c - y*s, x*s + y*c))
    vertex = {}
    if isinstance(entity, Dimension) and entity.vertex:
        x, y = entity.vertex
        vertex = {"vertex": (x*c-y*s, x*s+y*c)}
    return replace(entity, z1=entity.z1 * c - entity.x1 * s, x1=entity.z1 * s + entity.x1 * c,
                   z2=entity.z2 * c - entity.x2 * s, x2=entity.z2 * s + entity.x2 * c, **vertex)


def scale(entity, factor):
    if isinstance(entity, (Curve, ReferenceImage, Lettering)):
        return entity.scale(factor)
    if isinstance(entity, Bezier):
        return entity.transform(lambda x, y: (x*factor, y*factor))
    attributes = {"offset": entity.offset * abs(factor)} if isinstance(entity, Dimension) else {}
    if isinstance(entity, Dimension) and entity.vertex:
        attributes["vertex"] = tuple(value*factor for value in entity.vertex)
    return replace(entity, z1=entity.z1 * factor, x1=entity.x1 * factor,
                   z2=entity.z2 * factor, x2=entity.x2 * factor, **attributes)


def mirror(entity):
    if isinstance(entity, (Curve, ReferenceImage, Lettering)):
        return entity.mirror()
    if isinstance(entity, Bezier):
        return entity.transform(lambda x, y: (x, -y))
    attributes = {"offset": -entity.offset} if isinstance(entity, Dimension) else {}
    if isinstance(entity, Dimension) and entity.vertex:
        attributes["vertex"] = (entity.vertex[0], -entity.vertex[1])
    return replace(entity, x1=-entity.x1, x2=-entity.x2, **attributes)


def segments(points, closed=False, layer="Drawing"):
    points = list(points)
    if closed:
        points.append(points[0])
    return [Line(*a, *b, layer=layer) for a, b in zip(points, points[1:])]


def outline(x, y, outer, inner, count, angle):
    if not all(isfinite(value) for value in (x, y, outer, inner, count, angle)):
        raise ValueError("Polygon dimensions must be finite.")
    if not 3 <= count <= 100 or count != int(count) or not 0 < inner <= outer:
        raise ValueError("Enter 3 to 100 points and positive, ordered radii.")
    radii = [outer, inner] * int(count) if inner < outer else [outer] * int(count)
    return segments([(x + r * cos(radians(angle + i * 360 / len(radii))),
                      y + r * sin(radians(angle + i * 360 / len(radii))))
                     for i, r in enumerate(radii)], True)


def group_bounds(entities):
    boxes = [bounds(entity) for entity in entities]
    return (min(box[0] for box in boxes), min(box[1] for box in boxes),
            max(box[2] for box in boxes), max(box[3] for box in boxes))


def aligned(entities, command, sheet):
    objects = {}
    for index, entity in enumerate(entities):
        objects.setdefault(entity.group or index, []).append((index, entity))
    chunks = list(objects.values())
    boxes = [group_bounds([entity for index, entity in chunk]) for chunk in chunks]
    left, bottom = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, top = max(b[2] for b in boxes), max(b[3] for b in boxes)
    cx, cy = (left + right) / 2, (bottom + top) / 2
    sheet_x, sheet_y, width, height = sheet
    x, y = sheet_x + width / 2 - cx, sheet_y + height / 2 - cy
    result = list(entities)
    horizontal = command == "distribute"
    distributed = {}
    if command in ("distribute", "distribute_y") and len(chunks) > 2:
        coord = 0 if horizontal else 1
        centers = {i: (box[coord] + box[coord + 2]) / 2 for i, box in enumerate(boxes)}
        order = sorted(centers, key=centers.get)
        start, end = centers[order[0]], centers[order[-1]]
        distributed = {i: start + rank * (end - start) / (len(order) - 1) - centers[i]
                       for rank, i in enumerate(order)}
    for index, (chunk, (a, b, c, d)) in enumerate(zip(chunks, boxes)):
        dx, dy = {
            "center_job": (x, y), "center_job_x": (x, 0), "center_job_y": (0, y),
            "align": (left-a, 0), "align_right": (right-c, 0), "align_top": (0, top-d),
            "align_bottom": (0, bottom-b), "align_centers": (cx-(a+c)/2, cy-(b+d)/2),
            "align_x": (cx-(a+c)/2, 0), "align_y": (0, cy-(b+d)/2),
            "distribute": (distributed.get(index, 0), 0), "distribute_y": (0, distributed.get(index, 0)),
        }[command]
        for entity_index, entity in chunk:
            result[entity_index] = move(entity, dx, dy)
    return result


def closed_loops(entities):
    """Recover independent, simple loops from unordered straight segments."""
    if not all(type(entity) is Line for entity in entities):
        raise ValueError("Select closed straight-edge outlines.")
    remaining = list(entities)
    loops = []
    while remaining:
        line = remaining.pop(0)
        vertices = [(line.z1, line.x1), (line.z2, line.x2)]
        while vertices[-1] != vertices[0]:
            for index, line in enumerate(remaining):
                p, q = (line.z1, line.x1), (line.z2, line.x2)
                if vertices[-1] in (p, q):
                    vertices.append(q if vertices[-1] == p else p)
                    remaining.pop(index)
                    break
            else:
                raise ValueError("Close every selected outline before applying a boolean.")
        loops.append(vertices)
    return loops


def circle_boolean(a, b, command):
    """Analytic set operations on two filled circles, preserving arc boundaries."""
    from math import acos, atan2, degrees, dist

    r1, r2 = a.major, b.major
    distance = dist((a.z1, a.x1), (b.z1, b.x1))
    if distance >= r1 + r2:
        return [a,b] if command == "weld" else [a] if command == "subtract" else []
    if distance <= abs(r1-r2):
        outer, inner = (a,b) if r1 >= r2 else (b,a)
        if command == "weld":
            return [outer]
        if command == "intersect":
            return [inner]
        if outer is b or (distance == 0 and r1 == r2):
            return []
        from uuid import uuid4

        group = uuid4().hex
        return [replace(a,sweep=360,group=group,uid=None), replace(b,sweep=-360,group=group,uid=None)]
    bearing = degrees(atan2(b.x1-a.x1, b.z1-a.z1))
    triangle = (distance*distance + r1*r1 - r2*r2)/(2*distance*r1)
    half1 = degrees(acos(max(-1, min(1, triangle))))
    triangle = (distance*distance + r2*r2 - r1*r1)/(2*distance*r2)
    half2 = degrees(acos(max(-1, min(1, triangle))))

    def inside(circle, direction, half):
        return replace(circle, rotation=0, start=direction-half, sweep=2*half)

    def outside(circle, direction, half):
        return replace(circle, rotation=0, start=direction+half, sweep=360-2*half)

    if command == "weld":
        return [outside(a, bearing, half1), outside(b, bearing+180, half2)]
    if command == "intersect":
        return [inside(a, bearing, half1), inside(b, bearing+180, half2)]
    trim = inside(b, bearing+180, half2)
    return [outside(a, bearing, half1), replace(trim, start=trim.start+trim.sweep, sweep=-trim.sweep)]


def boolean(entities, command):
    if len(entities) == 2 and all(isinstance(entity, Curve) and entity.major == entity.minor
                                  and abs(entity.sweep) == 360 for entity in entities):
        return circle_boolean(*entities, command)
    if any(isinstance(entity, (Curve, Bezier)) or entity.group is not None for entity in entities):
        from cnc_lathe.region import region_boolean

        return region_boolean(entities, command)
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    polygons = [Polygon(loop) for loop in closed_loops(entities)]
    if not polygons or any(not polygon.is_valid or polygon.area == 0 for polygon in polygons):
        raise ValueError("Each selected outline must be a closed, simple polygon.")
    if command == "weld":
        outcome = unary_union(polygons)
    elif len(polygons) != 2:
        raise ValueError("Select exactly two closed outlines.")
    elif command == "intersect":
        outcome = polygons[0].intersection(polygons[1])
    else:
        outcome = polygons[0].difference(polygons[1])
    polygons = [outcome] if outcome.geom_type == "Polygon" else list(getattr(outcome, "geoms", []))
    return [line for polygon in polygons if polygon.geom_type == "Polygon" and not polygon.is_empty
            for ring in (polygon.exterior, *polygon.interiors) for line in segments(ring.coords, layer=entities[0].layer)]


def closest_endpoints(first, second):
    a = ((first.z1, first.x1), (first.z2, first.x2))
    b = ((second.z1, second.x1), (second.z2, second.x2))
    return min(((i, j, p, q) for i, p in enumerate(a) for j, q in enumerate(b)),
               key=lambda entry: (entry[2][0] - entry[3][0])**2 + (entry[2][1] - entry[3][1])**2)


def join_pair(first, second, method):
    from math import dist, hypot
    from cnc_lathe.region import point, tangent

    edges = (first,) if second is None else (first, second)
    if any(type(edge) not in (Line, Curve, Bezier) for edge in edges):
        raise ValueError("Select open lines, arcs or Bézier spans.")
    if any(dist(point(edge, 0), point(edge, 1)) <= 1e-10 for edge in edges):
        raise ValueError("A selected vector is already closed.")
    if second is None:
        second = first
        i, j, p, q = 1, 0, point(first, 1), point(first, 0)
    else:
        i, j, p, q = min(((i, j, point(first, i), point(second, j))
                          for i in (0, 1) for j in (0, 1)), key=lambda candidate: dist(*candidate[2:]))
    gap = dist(p, q)
    if gap <= 1e-10:
        raise ValueError("The closest endpoints already meet.")
    style = {"layer": first.layer, "appearance": first.appearance}
    if method == "join_straight":
        connector = Line(*p, *q, **style)
    elif method == "join_move":
        if len(edges) != 2 or any(isinstance(edge, Curve) for edge in edges):
            raise ValueError("Move Endpoints requires two lines or Bézier spans. Use a connector to preserve an arc.")
        center = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        return [edit_node(edge, (3 if isinstance(edge, Bezier) else 1) if end else 0, *center)
                for edge, end in ((first, i), (second, j))]
    else:
        controls = []
        for edge, end, endpoint in ((first, i, p), (second, j, q)):
            dx, dy = tangent(edge, end)
            length = hypot(dx, dy)
            if not length:
                raise ValueError("A selected endpoint has no defined tangent. Use a straight connector.")
            reach = (gap / 3 if end else -gap / 3) / length
            controls.append((endpoint[0]+dx*reach, endpoint[1]+dy*reach))
        connector = Bezier(*p, *controls[0], *controls[1], *q, **style)
    return [first, connector, second] if len(edges) == 2 else [first, connector]


def extend_line(edge, distance, endpoint):
    from math import hypot

    if type(edge) is not Line:
        raise ValueError("Extension requires straight edges.")
    dx, dy = edge.z2 - edge.z1, edge.x2 - edge.x1
    length = hypot(dx, dy)
    if length + distance <= 0:
        raise ValueError("The new edge length must be positive.")
    dx, dy = dx * distance / length, dy * distance / length
    if endpoint == 0:
        return replace(edge, z1=edge.z1-dx, x1=edge.x1-dy)
    return replace(edge, z2=edge.z2+dx, x2=edge.x2+dy)


def trim_to_boundary(edges):
    from cnc_lathe.region import clip_to_profile, ordered_wires

    if len(edges) < 2:
        raise ValueError("Select a closed boundary followed by one or more target edges.")
    left,bottom,right,top = group_bounds(edges)
    tolerance = max(right-left,top-bottom)*1e-9
    for index in range(1,len(edges)):
        try:
            wires = ordered_wires(edges[:index],tolerance)
        except ValueError:
            continue
        if len(wires) == 1:
            return clip_to_profile(edges[:index],edges[index:])
    raise ValueError("The first entities must form one closed trim boundary.")


def corner(first, second, size, chamfer=False):
    """Replace a shared straight-edge corner with a tangent arc or equal-setback bevel."""
    from math import acos, dist, hypot, tan
    from cnc_lathe.curves import arc_through

    if type(first) is not Line or type(second) is not Line or not isfinite(size) or size <= 0:
        raise ValueError("Select two straight edges and enter a positive radius or setback.")
    i, j, vertex, other = closest_endpoints(first, second)
    if vertex != other:
        raise ValueError("The selected edges must meet at one endpoint.")
    directions, lengths = [], []
    for edge, endpoint in ((first, i), (second, j)):
        far = (edge.z2, edge.x2) if endpoint == 0 else (edge.z1, edge.x1)
        lengths.append(dist(vertex, far))
        directions.append(tuple((a - b) / lengths[-1] for a, b in zip(far, vertex)))
    dot = sum(a*b for a, b in zip(*directions))
    if abs(dot) >= 1 - 1e-12:
        raise ValueError("The edges must meet at a nonstraight corner.")
    half_angle = acos(dot) / 2
    setback = size if chamfer else size / tan(half_angle)
    if setback >= min(lengths):
        raise ValueError("The corner treatment is larger than a selected edge.")
    p, q = [tuple(a + setback * b for a, b in zip(vertex, direction)) for direction in directions]
    if chamfer:
        shape = Line(*p, *q, layer=first.layer)
    else:
        axis = tuple(a+b for a, b in zip(*directions))
        step = size / sin(half_angle) - size
        midpoint = tuple(a + step*b/hypot(*axis) for a, b in zip(vertex, axis))
        shape = replace(arc_through(p, midpoint, q), layer=first.layer)
    result = []
    for edge, endpoint, point in ((first, i, p), (second, j, q)):
        result.append(replace(edge, **dict(zip(("z1", "x1") if endpoint == 0 else ("z2", "x2"), point))))
    return [result[0], shape, result[1]]


def bounding_outline(entities, layer):
    boxes = [bounds(entity) for entity in entities]
    x, y = min(box[0] for box in boxes), min(box[1] for box in boxes)
    a, b = max(box[2] for box in boxes), max(box[3] for box in boxes)
    if x == a or y == b:
        raise ValueError("The selection has no two-dimensional extent.")
    return segments([(x, y), (a, y), (a, b), (x, b)], True, layer=layer)


def path_copies(entities, count, follow_tangent):
    """Position copies at equal arc-length stations on a straight or circular guide."""
    from math import atan2, degrees

    if len(entities) < 2 or not 2 <= count <= 100 or count * len(entities) > 20000:
        raise ValueError("Choose source entities, one guide, and 2–100 positions.")
    source, guide = entities[:-1], entities[-1]
    boxes = [bounds(entity) for entity in source]
    cx = (min(box[0] for box in boxes) + max(box[2] for box in boxes)) / 2
    cy = (min(box[1] for box in boxes) + max(box[3] for box in boxes)) / 2
    if type(guide) is Line:
        dx, dy = guide.z2 - guide.z1, guide.x2 - guide.x1
        angle = degrees(atan2(dy, dx))

        def station(t):
            return guide.z1 + dx*t, guide.x1 + dy*t, angle
    elif isinstance(guide, Curve) and guide.major == guide.minor:
        def station(t):
            angle = guide.start + guide.sweep*t
            x, y = guide.point(angle)
            return x, y, angle + guide.rotation + (90 if guide.sweep > 0 else -90)
    else:
        raise ValueError("The last entity in drawing order must be a straight edge or circular guide.")
    output = []
    closed = isinstance(guide, Curve) and abs(guide.sweep) == 360
    for index in range(count):
        x, y, angle = station(index / (count if closed else count - 1))
        for entity in source:
            placed = move(entity, -cx, -cy)
            if follow_tangent:
                placed = rotate(placed, angle)
            output.append(move(placed, x, y))
    return output


def chain_vertices(edges, closed_allowed=True):
    """Return vertices of a single exact straight-edge chain and whether it closes."""
    if not edges or any(type(edge) is not Line for edge in edges):
        raise ValueError("Choose one connected chain of straight edges.")
    adjacency = {}
    for edge in edges:
        p, q = (edge.z1, edge.x1), (edge.z2, edge.x2)
        adjacency.setdefault(p, []).append(q)
        adjacency.setdefault(q, []).append(p)
    ends = [point for point, neighbors in adjacency.items() if len(neighbors) == 1]
    if len(ends) not in (0, 2) or any(len(items) > 2 for items in adjacency.values()):
        raise ValueError("The selected chain is branched or disconnected.")
    closed = not ends
    if closed and not closed_allowed:
        raise ValueError("Select an open chain.")
    points = [next(iter(adjacency)) if closed else ends[0]]
    remaining = set(adjacency) - {points[0]}
    while remaining:
        following = [point for point in adjacency[points[-1]] if point in remaining]
        if not following:
            raise ValueError("The selection does not form a single chain.")
        point = following[0]
        points.append(point)
        remaining.remove(point)
    return points, closed


def fit_open_chain(edges):
    """Cubic interpolation through the vertices of one unbranched open chain."""
    points, _ = chain_vertices(edges, closed_allowed=False)
    padded = [points[0], *points, points[-1]]
    result = []
    for a, b, c, d in zip(padded, padded[1:], padded[2:], padded[3:]):
        e = tuple(value + (end - start)/6 for value, start, end in zip(b, a, c))
        f = tuple(value - (end - start)/6 for value, start, end in zip(c, b, d))
        result.append(Bezier(*b, *e, *f, *c, layer=edges[0].layer))
    return result


def trim_at(edge, cutters, x, y):
    """Remove one interval between native parametric crossings."""
    from math import dist
    from cnc_lathe.region import Boundary, intersections, point, portion, project_parameter, sample

    if type(edge) is not Line and not isinstance(edge,(Curve,Bezier)):
        raise ValueError("Trim supports straight, elliptical and cubic Bézier target edges.")
    cutters = [other for other in cutters if other is not edge and
               (type(other) is Line or isinstance(other,(Curve,Bezier)))]
    left,bottom,right,top = group_bounds([edge,*cutters])
    extent = max(right-left,top-bottom)
    accuracy = extent*1e-10
    chord = extent*2e-7
    source = Boundary(edge,sample(edge,chord))
    cuts = set()
    for cutter in cutters:
        boundary = Boundary(cutter,sample(cutter,chord))
        cuts.update(round(t,12) for t,_ in intersections(source,boundary,chord,accuracy))
    target = project_parameter(source,(x,y))
    closed = dist(point(edge,0),point(edge,1)) <= accuracy
    if closed:
        cuts = sorted({value % 1 for value in cuts})
        if len(cuts) < 2:
            raise ValueError("A closed curve needs at least two distinct intersections.")
        intervals = list(zip(cuts,cuts[1:]+[cuts[0]+1]))
        if target < cuts[0]:
            target += 1
    else:
        cuts = sorted({0.0,1.0,*cuts})
        if len(cuts) <= 2:
            raise ValueError("No interior intersections on the selected edge.")
        intervals = list(zip(cuts,cuts[1:]))
    removed = next((i for i,(a,b) in enumerate(intervals) if a <= target < b),len(intervals)-1)
    result = []
    for index,(a,b) in enumerate(intervals):
        if index == removed:
            continue
        if b > 1 and isinstance(edge,Bezier):
            result.append(portion(edge,a,1,edge.group))
            if b > 1+1e-10:
                result.append(portion(edge,0,b-1,edge.group))
        else:
            result.append(portion(edge,a,b,edge.group))
    return result


def join_open_edges(entities, tolerance):
    from math import dist

    if not isfinite(tolerance) or tolerance < 0 or any(type(edge) is not Line for edge in entities):
        raise ValueError("Choose straight edges and a nonnegative joining tolerance.")
    working = list(entities)
    while True:
        endpoints = {}
        for index, edge in enumerate(working):
            for side, point in enumerate(((edge.z1, edge.x1), (edge.z2, edge.x2))):
                endpoints.setdefault(point, []).append((index, side))
        if any(len(positions) > 2 for positions in endpoints.values()):
            raise ValueError("Selection already has a branched endpoint.")
        open_ends = [(point, *positions[0]) for point, positions in endpoints.items() if len(positions) == 1]
        distances = [(dist(a[0], b[0]), a, b) for i, a in enumerate(open_ends) for b in open_ends[i+1:] if a[1] != b[1]]
        if not distances:
            break
        gap, a, b = min(distances)
        if gap > tolerance:
            break
        for point, index, side in (a, b):
            center = tuple((x+y)/2 for x, y in zip(a[0], b[0]))
            working[index] = replace(working[index], **dict(zip(("z1", "x1") if side == 0 else ("z2", "x2"), center)))
    return working


def vector_texture(entities, pitch, angle, layer):
    """Clip parallel strokes to the union of closed, straight-edge outlines."""
    from math import ceil, floor
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    if not isfinite(pitch) or pitch <= 0:
        raise ValueError("Texture spacing must be positive.")
    geometry = [rotate(entity, -angle) for entity in entities]
    polygons = [Polygon(loop) for loop in closed_loops(geometry)]
    if not polygons or any(not polygon.is_valid or not polygon.area for polygon in polygons):
        raise ValueError("Select one or more simple closed straight outlines.")
    region = unary_union(polygons)
    left, bottom, right, top = region.bounds
    first, last = ceil(bottom/pitch), floor(top/pitch)
    if last - first > 2000:
        raise ValueError("Texture would exceed 2,000 strokes. Increase spacing.")
    result = []
    for row in range(first, last+1):
        y = row*pitch
        line = LineString([(left-1, y), (right+1, y)])
        clipped = region.intersection(line)
        for part in getattr(clipped, "geoms", (clipped,)):
            if part.geom_type == "LineString" and not part.is_empty:
                result.extend(rotate(edge, angle) for edge in segments(part.coords, layer=layer))
    return result


def shear(entity, factor, vertical=False):
    if not isfinite(factor):
        raise ValueError("The shear factor must be finite.")
    mapping = (lambda x, y: (x, y + factor*x)) if vertical else (lambda x, y: (x + factor*y, y))
    if isinstance(entity, Bezier):
        return entity.transform(mapping)
    if isinstance(entity, Curve):
        from math import atan2, degrees
        import numpy as np

        angle = radians(entity.rotation)
        axis_a = mapping(entity.major*cos(angle), entity.major*sin(angle))
        axis_b = mapping(-entity.minor*sin(angle), entity.minor*cos(angle))
        u, values, v = np.linalg.svd(np.column_stack((axis_a, axis_b)))
        if np.linalg.det(u) < 0:
            u[:, 1] *= -1
            v[1, :] *= -1
        x, y = mapping(entity.z1, entity.x1)
        return replace(entity, z1=x, x1=y, major=float(values[0]), minor=float(values[1]),
                       rotation=degrees(atan2(u[1,0],u[0,0])),
                       start=entity.start+degrees(atan2(v[1,0],v[0,0])))
    if type(entity) is not Line:
        raise ValueError("Shear requires straight edges, cubic Béziers, or analytic curves.")
    a, b = mapping(entity.z1, entity.x1)
    c, d = mapping(entity.z2, entity.x2)
    return replace(entity, z1=a, x1=b, z2=c, x2=d)


def nest_rectangular(entities, sheet, gap):
    """Place grouped pieces by exact axis-aligned bounds using deterministic shelves."""
    if not isfinite(gap) or gap < 0:
        raise ValueError("Clearance must be finite and nonnegative.")
    left, bottom, width, height = sheet
    groups = {}
    for index, entity in enumerate(entities):
        groups.setdefault(entity.group or index, []).append(entity)
    pieces = []
    for members in groups.values():
        boxes = [bounds(entity) for entity in members]
        a, b = min(box[0] for box in boxes), min(box[1] for box in boxes)
        c, d = max(box[2] for box in boxes), max(box[3] for box in boxes)
        pieces.append((a, b, c-a, d-b, members))
    pieces.sort(key=lambda piece: (piece[3], piece[2]), reverse=True)
    x, y, shelf = gap, gap, 0
    result = []
    for a, b, w, h, members in pieces:
        if x + w + gap > width and x > gap:
            y += shelf + gap
            x, shelf = gap, 0
        if x + w + gap > width or y + h + gap > height:
            raise ValueError("Selected parts do not fit on the drawing sheet with this clearance.")
        result.extend(move(entity, left+x-a, bottom+y-b) for entity in members)
        x += w + gap
        shelf = max(shelf, h)
    return result


def entity_length(entity):
    """Analytic straight/circular lengths and quadrature for other supported curves."""
    from math import hypot
    if isinstance(entity, Line):
        return hypot(entity.z2-entity.z1, entity.x2-entity.x1)
    if isinstance(entity, Curve) and entity.major == entity.minor:
        return abs(radians(entity.sweep))*entity.major
    if isinstance(entity, Curve):
        start, span = radians(entity.start), radians(entity.sweep)

        def speed(t):
            angle = start + span*t
            return abs(span)*hypot(entity.major*sin(angle), entity.minor*cos(angle))
    elif isinstance(entity, Bezier):
        points = entity.points

        def speed(t):
            u = 1-t
            return 3*hypot(*(u*u*(b-a) + 2*u*t*(c-b) + t*t*(d-c) for a, b, c, d in zip(*points)))
    else:
        return None

    def simpson(a, b, fa, fm, fb):
        return (b-a)*(fa+4*fm+fb)/6

    def integrate(a, b, fa, fm, fb, estimate, tolerance, depth):
        midpoint = (a+b)/2
        left, right = speed((a+midpoint)/2), speed((midpoint+b)/2)
        i = simpson(a, midpoint, fa, left, fm)
        j = simpson(midpoint, b, fm, right, fb)
        delta = i+j-estimate
        if depth == 0 or abs(delta) <= 15*tolerance:
            return i+j+delta/15
        return (integrate(a, midpoint, fa, left, fm, i, tolerance/2, depth-1) +
                integrate(midpoint, b, fm, right, fb, j, tolerance/2, depth-1))

    total = 0
    for index in range(8):
        a, b = index/8, (index+1)/8
        fa, fm, fb = speed(a), speed((a+b)/2), speed(b)
        estimate = simpson(a, b, fa, fm, fb)
        total += integrate(a, b, fa, fm, fb, estimate, max(1e-11, estimate*1e-10), 16)
    return total


def editing_nodes(entity):
    if isinstance(entity, Bezier):
        return entity.points
    if isinstance(entity, Curve):
        points = ((entity.z1, entity.x1), entity.point(0))
        if entity.major != entity.minor:
            points += (entity.point(90),)
        if abs(entity.sweep) != 360:
            points += (entity.point(entity.start), entity.point(entity.start+entity.sweep))
        return points
    if isinstance(entity, Line):
        return ((entity.z1, entity.x1), (entity.z2, entity.x2))
    return ()


def edit_node(entity, index, x, y):
    from math import atan2, degrees, hypot

    if isinstance(entity, Bezier):
        keys = (("z1", "x1"), ("c1x", "c1y"), ("c2x", "c2y"), ("z2", "x2"))
        return replace(entity, **dict(zip(keys[index], (x, y))))
    if isinstance(entity, Curve):
        if index == 0:
            return replace(entity, z1=x, x1=y)
        dx, dy = x-entity.z1, y-entity.x1
        circular = entity.major == entity.minor
        if index == 1:
            angle = degrees(atan2(dy, dx))
            radius = hypot(dx, dy)
            return replace(entity, major=radius, minor=radius if circular else entity.minor,
                           rotation=angle)
        rotation = radians(entity.rotation)
        u, v = dx*cos(rotation)+dy*sin(rotation), -dx*sin(rotation)+dy*cos(rotation)
        if not circular and index == 2:
            return replace(entity, minor=abs(v))
        start_handle = index == (2 if circular else 3)
        angle = degrees(atan2(v/entity.minor, u/entity.major))
        start = angle if start_handle else entity.start
        end = entity.start+entity.sweep if start_handle else angle
        sign = 1 if entity.sweep > 0 else -1
        span = ((end-start)*sign) % 360 * sign
        return replace(entity, start=start, sweep=span)
    key = ("z1", "x1") if index == 0 else ("z2", "x2")
    return replace(entity, **dict(zip(key, (x, y))))


def rectangle_outline(width, height, corner_size=0, corner="Sharp"):
    if not all(isfinite(value) for value in (width, height, corner_size)) or min(width, height) <= 0 or corner_size < 0:
        raise ValueError("Enter positive rectangle dimensions and a nonnegative corner size.")
    if not corner_size or corner == "Sharp":
        return segments([(0,0),(width,0),(width,height),(0,height)], True)
    if corner_size * 2 >= min(width, height):
        raise ValueError("Corner size must be less than half the shorter side.")
    r = corner_size
    points = [(r,0), (width-r,0), (width,r), (width,height-r),
              (width-r,height), (r,height), (0,height-r), (0,r)]
    if corner == "Chamfer":
        return segments(points, True)
    edges = [Line(*points[index], *points[index+1]) for index in (0,2,4,6)]
    centers = [(width-r,r), (width-r,height-r), (r,height-r), (r,r)]
    return [entity for index, edge in enumerate(edges)
            for entity in (edge, Curve(*centers[index], r, r, start=-90+index*90, sweep=90))]


def bulged_chain(entities):
    """Encode a connected line/circular-arc chain without shape tessellation."""
    from math import tan

    ordered = []
    adjacency = {}
    for index, entity in enumerate(entities):
        if type(entity) is Line:
            points = ((entity.z1, entity.x1), (entity.z2, entity.x2))
            bulge = 0
        elif isinstance(entity, Curve) and entity.major == entity.minor and abs(entity.sweep) < 360:
            points = (entity.point(entity.start), entity.point(entity.start+entity.sweep))
            bulge = tan(radians(entity.sweep)/4)
        else:
            raise ValueError("Only straight and circular edges can become a DXF polyline.")
        keys = [tuple(round(value, 10) for value in point) for point in points]
        if keys[0] == keys[1]:
            raise ValueError("A polyline edge has coincident endpoints.")
        for side, key in enumerate(keys):
            adjacency.setdefault(key, []).append((index, side))
        ordered.append((points, keys, bulge))
    ends = [key for key, links in adjacency.items() if len(links) == 1]
    if len(ends) not in (0, 2) or any(len(links) > 2 for links in adjacency.values()):
        raise ValueError("The selection is not a single chain.")
    current = ends[0] if ends else ordered[0][1][0]
    start = current
    used = set()
    output = []
    while len(used) < len(ordered):
        next_edge = next(((index, side) for index, side in adjacency[current] if index not in used), None)
        if next_edge is None:
            raise ValueError("The selection includes disconnected edges.")
        index, side = next_edge
        points, keys, bulge = ordered[index]
        output.append((*points[side], -bulge if side else bulge))
        used.add(index)
        current = keys[1-side]
    closed = start == current
    if not closed:
        output.append((*points[1-side], 0))
    return output, closed


def validate_geometry(entities):
    """Report repeated primitives, straight-edge topology and unsupported categories."""
    from collections import Counter
    from shapely.geometry import LineString
    from shapely.strtree import STRtree

    duplicates = Counter()
    straight = []
    for entity in entities:
        if type(entity) is Line:
            a, b = sorted(((entity.z1, entity.x1), (entity.z2, entity.x2)))
            key = ("line", a, b)
            straight.append(LineString((a, b)))
        elif isinstance(entity, Curve):
            angle = entity.rotation % 360
            if entity.major == entity.minor and abs(entity.sweep) == 360:
                key = ("circle", entity.z1, entity.x1, entity.major)
            else:
                start = entity.start if entity.sweep > 0 else entity.start+entity.sweep
                key = ("curve", entity.z1, entity.x1, entity.major, entity.minor, angle, start % 360, abs(entity.sweep))
        elif isinstance(entity, Bezier):
            points = min(entity.points, entity.points[::-1])
            key = ("bezier", points)
        else:
            continue
        duplicates[key] += 1
    vertices = Counter(point for line in straight for point in line.coords)
    crosses = 0
    overlaps = 0
    if straight:
        unique_edges = list({line.wkb: line for line in straight}.values())
        tree = STRtree(unique_edges)
        for i, edge in enumerate(unique_edges):
            for j in tree.query(edge, predicate="intersects"):
                if j <= i:
                    continue
                crosses += int(edge.crosses(unique_edges[j]))
                overlaps += int(edge.overlaps(unique_edges[j]) or edge.contains(unique_edges[j])
                                or unique_edges[j].contains(edge))
    return {
        "duplicates": sum(count-1 for count in duplicates.values()),
        "open_ends": sum(count == 1 for count in vertices.values()),
        "branch_points": sum(count > 2 for count in vertices.values()),
        "crossings": crosses,
        "overlaps": overlaps,
        "nonstraight": len(entities)-len(straight),
    }


def flattened_curve(entity, tolerance):
    """Bound chord deviation on an ellipse or polynomial Bézier curve."""
    from math import ceil, hypot, pi
    if not isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Curve tolerance must be positive.")
    if isinstance(entity, Curve):
        # The linear interpolation error of each ellipse interval is bounded
        # by h²/8 times the maximum second derivative in that interval.
        resolution = min(pi/4, (8*tolerance / max(entity.major, entity.minor))**.5)
        intervals = ceil(abs(radians(entity.sweep))/resolution)
        if intervals > 20000:
            raise ValueError("Curve tolerance would require more than 20,000 segments.")
        return [entity.point(entity.start + i*entity.sweep/intervals) for i in range(intervals+1)]
    if isinstance(entity, Bezier):
        def midpoint(a, b):
            return tuple((x+y)/2 for x, y in zip(a, b))

        def error(point, a, b):
            dx, dy = b[0]-a[0], b[1]-a[1]
            length = dx*dx+dy*dy
            t = min(1, max(0, ((point[0]-a[0])*dx+(point[1]-a[1])*dy)/length)) if length else 0
            return hypot(point[0]-a[0]-t*dx, point[1]-a[1]-t*dy)

        result = [entity.points[0]]

        def split(a, b, c, d, depth):
            if max(error(b,a,d), error(c,a,d)) <= tolerance:
                result.append(d)
                return
            if depth >= 16 or len(result) >= 20000:
                raise ValueError("Curve tolerance would require more than 20,000 segments.")
            ab, bc, cd = midpoint(a,b), midpoint(b,c), midpoint(c,d)
            l, r = midpoint(ab,bc), midpoint(bc,cd)
            mid = midpoint(l,r)
            split(a,ab,l,mid,depth+1)
            split(mid,r,cd,d,depth+1)

        split(*entity.points, 0)
        return result
    raise ValueError("Choose an ellipse or cubic Bézier curve.")


def offset_entities(entities, distance, tolerance):
    from math import hypot
    from shapely.geometry import LinearRing, LineString, Polygon

    if not isfinite(distance) or distance == 0:
        raise ValueError("Offset distance must be finite and nonzero.")
    chunks = {}
    for index, entity in enumerate(entities):
        chunks.setdefault(entity.group or index, []).append(entity)
    result = []
    for chunk in chunks.values():
        entity = chunk[0]
        if len(chunk) == 1 and isinstance(entity, Curve) and entity.major == entity.minor:
            radial = -distance if entity.sweep > 0 else distance
            result.append(replace(entity, major=entity.major+radial, minor=entity.minor+radial))
            continue
        if len(chunk) == 1 and type(entity) is Line:
            dx, dy = entity.z2-entity.z1, entity.x2-entity.x1
            length = hypot(dx,dy)
            result.append(move(entity, -dy*distance/length, dx*distance/length))
            continue
        if any(isinstance(member, Dimension) for member in chunk):
            raise ValueError("Dimensions describe geometry and cannot be offset as profiles.")
        if len(chunk) > 1 and all(type(member) is Line for member in chunk):
            points, closed = chain_vertices(chunk)
        elif len(chunk) > 1:
            from cnc_lathe.region import sample, ordered_wires, point
            from math import dist

            chains = ordered_wires(chunk, tolerance*0.01, require_closed=False)
            if len(chains) != 1:
                raise ValueError("Select a connected offset profile.")
            wire, = chains
            closed = dist(point(wire[0],0),point(wire[-1],1)) <= tolerance*0.01
            points = [p for edge in wire for p in list(sample(edge,tolerance).coords)[:-1]]
            if not closed:
                points.append(point(wire[-1],1))
        else:
            points = flattened_curve(entity, tolerance)
            closed = isinstance(entity, Curve) and abs(entity.sweep) == 360
            if closed:
                points = points[:-1]
        if closed:
            ring = LinearRing(points)
            region = Polygon(ring)
            if not region.is_valid:
                raise ValueError("Closed offset profiles must be simple.")
            expanded = region.buffer(-distance if ring.is_ccw else distance, join_style="mitre")
            polygons = getattr(expanded, "geoms", (expanded,))
            curves = [ring for polygon in polygons if not polygon.is_empty
                      for ring in (polygon.exterior, *polygon.interiors)]
        else:
            expanded = LineString(points).offset_curve(distance, join_style="mitre")
            curves = [part for part in getattr(expanded, "geoms", (expanded,)) if not part.is_empty]
        for curve in curves:
            result.extend(replace(edge, appearance=entity.appearance) for edge in segments(curve.coords, layer=entity.layer))
    if not result:
        raise ValueError("The offset collapsed the profile.")
    return result
