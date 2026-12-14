"""Recover editable vector parameters from existing geometry."""
from math import atan2, cos, degrees, hypot, radians, sin

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.geometry import group_bounds, move, rectangle_outline, rotate
from cnc_lathe.lettering import Lettering
from cnc_lathe.project import Dimension, Line


def points(edge):
    if isinstance(edge, Curve):
        return tuple(edge.point(edge.start+edge.sweep*f) for f in (0, .5, 1))
    return ((edge.z1, edge.x1), (edge.z2, edge.x2))


def rectangle_parameters(edges, units):
    """Match a four-edge, chamfered or rounded rectangle to the CAD constructor."""
    if len(edges) not in (4, 8) or type(edges[0]) is not Line:
        return None
    if any(type(edge) not in (Line, Curve) for edge in edges):
        return None
    first = edges[0]
    angle = degrees(atan2(first.x2-first.x1, first.z2-first.z1)) % 180
    local = [rotate(edge, -angle) for edge in edges]
    x, y, right, top = group_bounds(local)
    width, height = right-x, top-y
    if min(width, height) <= 0:
        return None
    if len(edges) == 4:
        corner, radius = "Sharp", 0
    elif any(isinstance(edge, Curve) for edge in edges):
        corner = "Round"
        radius = next(edge.major for edge in edges if isinstance(edge, Curve))
    else:
        corner = "Chamfer"
        radius = abs(local[1].z2-local[1].z1)
    try:
        ideal = rectangle_outline(width, height, radius, corner)
    except ValueError:
        return None
    tolerance = 1e-7*max(width, height, 1)
    unmatched = [points(move(edge, -x, -y)) for edge in local]
    for edge in ideal:
        expected = points(edge)
        for index, actual in enumerate(unmatched):
            if len(actual) == len(expected) and any(
                    all(hypot(a-c, b-d) <= tolerance for (a, b), (c, d) in zip(expected, sequence))
                    for sequence in (actual, actual[::-1])):
                unmatched.pop(index)
                break
        else:
            return None
    cosine, sine = cos(radians(angle)), sin(radians(angle))
    z, radial = x*cosine-y*sine, x*sine+y*cosine
    return "rectangle_size", (z*units, radial*units, width*units, height*units, angle), (corner, radius*units)


def vector_parameters(entities, units):
    if len(entities) != 1:
        groups = {edge.group for edge in entities}
        return rectangle_parameters(entities, units) if len(groups) == 1 and None not in groups else None
    edge = entities[0]
    if type(edge) is Line:
        return "line", tuple(value*units for point in points(edge) for value in point), None
    if isinstance(edge, Lettering):
        values = (edge.text, edge.z1*units, edge.x1*units, edge.height*units, edge.family, edge.rotation)
        bounded = edge.width_limit or edge.height_limit or "\n" in edge.text
        if bounded:
            values += (edge.width_limit*units, edge.height_limit*units)
        return "boxed_text" if bounded else "text", values, None
    if isinstance(edge, Bezier):
        return "spline", tuple(value*units for point in edge.points for value in point), None
    if isinstance(edge, Curve):
        center = (edge.z1*units, edge.x1*units)
        if abs(edge.sweep) != 360:
            return "edit_curve", (*center, edge.major*units, edge.minor*units, edge.rotation, edge.start, edge.sweep), None
        if edge.major == edge.minor:
            return "circle", (*center, edge.major*units), None
        return "ellipse", (*center, edge.major*units, edge.minor*units, edge.rotation), None
    if isinstance(edge, Dimension) and edge.mode == "linear" and not edge.source_uid:
        return "dimension", (edge.z1*units, edge.x1*units, edge.z2*units, edge.x2*units, edge.offset*units), None
    return None
