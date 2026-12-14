from dataclasses import replace
from math import pi

import pytest
from shapely.geometry import Polygon

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.geometry import boolean, group_bounds, segments
from cnc_lathe.project import Line
from cnc_lathe.region import ordered_wires, portion, sample


def area(edges):
    result = 0
    for wire in ordered_wires(edges, 1e-7):
        points = [p for edge in wire for p in list(sample(edge, 1e-6).coords)[:-1]]
        polygon = Polygon(points)
        result += polygon.area if polygon.exterior.is_ccw else -polygon.area
    return result


@pytest.mark.parametrize(("operation", "expected"), [("intersect", 2*pi), ("subtract", 2*pi), ("weld", 2*pi+12)])
def test_ellipse_and_clipping_box_keep_analytic_boundaries(operation, expected):
    ellipse = Curve(0,0,4,1)
    clip = [replace(edge,group="clip") for edge in segments([(0,-1.5),(4,-1.5),(4,1.5),(0,1.5)],True)]
    result = boolean([ellipse,*clip],operation)
    if operation != "weld":
        assert area(result) == pytest.approx(expected,abs=2e-5)
    else:
        assert area(result) == pytest.approx(12+2*pi,abs=2e-5)
    assert any(isinstance(edge,Curve) and edge.major == 4 and edge.minor == 1 for edge in result)


def test_two_offset_ellipses_use_exact_conic_segments():
    a,b = Curve(0,0,4,2),Curve(4,0,4,2)
    result = boolean([a,b],"intersect")
    assert all(isinstance(edge,Curve) for edge in result)
    assert group_bounds(result) == pytest.approx((0,-3**.5,4,3**.5),abs=2e-8)


def test_cubic_region_keeps_de_casteljau_portions():
    roof = Bezier(0,0,0,4,4,4,4,0,group="roof")
    box = [replace(edge,group="box") for edge in segments([(2,-1),(6,-1),(6,5),(2,5)],True)]
    result = boolean([roof,Line(4,0,0,0,group="roof"),*box],"intersect")
    cubic, = [edge for edge in result if isinstance(edge,Bezier)]
    expected = portion(roof,1,.5,cubic.group)
    for point, known in zip(cubic.points,expected.points):
        assert point == pytest.approx(known,abs=2e-8)
    assert len(ordered_wires(result,1e-7)) == 1


def test_coincident_cubic_boundaries_with_different_splits():
    roof = Bezier(0,0,0,4,4,4,4,0,group="original")
    floor = Line(4,0,0,0,group="original")
    other = [portion(roof,0,.5,"split"),portion(roof,.5,1,"split"),replace(floor,group="split")]
    result = boolean([roof,floor,*other],"weld")
    assert len([edge for edge in result if type(edge) is Line]) == 1
    assert area(result) == pytest.approx(abs(area([roof,floor])),abs=2e-5)
    assert boolean([roof,floor,*other],"subtract") == []


def test_coincident_straight_boundary_has_single_welded_outline():
    left = [replace(edge,group="left") for edge in segments([(0,0),(2,0),(2,2),(0,2)],True)]
    right = [replace(edge,group="right") for edge in segments([(2,0),(4,0),(4,2),(2,2)],True)]
    merged = boolean(left+right,"weld")
    assert len(ordered_wires(merged,1e-7)) == 1
    assert area(merged) == 8
    assert boolean(left+right,"intersect") == []


def test_hole_stays_with_outer_profile_in_followup_operation():
    outer,inner = Curve(0,0,4,3),Curve(0,0,2,1)
    hole = boolean([outer,inner],"subtract")
    assert len({edge.group for edge in hole}) == 1
    assert area(hole) == pytest.approx(10*pi,abs=5e-5)
    probe = Curve(0,0,1,.5)
    assert boolean([*hole,probe],"intersect") == []


def test_two_cubic_domains_split_and_retain_cubic_intersections():
    a = Bezier(0,0,0,4,4,4,4,0,group="a")
    b = Bezier(2,0,2,4,6,4,6,0,group="b")
    first = Line(4,0,0,0,group="a")
    second = Line(6,0,2,0,group="b")
    intersection = boolean([a,first,b,second],"intersect")
    assert len([edge for edge in intersection if isinstance(edge,Bezier)]) == 2
    assert len(ordered_wires(intersection,1e-7)) == 1
    assert group_bounds(intersection)[:3] == pytest.approx((2,0,4),abs=1e-8)
    assert area(intersection) > 3


def test_elliptic_trim_retains_native_ellipse_and_bezier():
    from cnc_lathe.geometry import trim_to_boundary
    boundary = Curve(0,0,3,2)
    target = Bezier(-5,0,-2,1,2,1,5,0)
    result = trim_to_boundary([boundary,target])
    assert result[0] == boundary
    cut, = result[1:]
    assert isinstance(cut,Bezier)
    for x,y in (cut.point(0),cut.point(1)):
        assert (x/3)**2+(y/2)**2 == pytest.approx(1,abs=1e-9)
    assert cut.point(.5) == pytest.approx((0,.75))


def test_shallow_noncoincident_cubic_span_remains_distinct():
    from cnc_lathe.region import _deduplicate
    from dataclasses import replace

    roof = Bezier(0,0,1,3,3,3,4,0)
    higher = replace(roof,c1y=3.000001,c2y=3.000001)
    assert len(_deduplicate([roof,higher],1e-9,1e-5)) == 2


def test_cubic_trimming_between_two_lines_retains_exact_control_geometry():
    from cnc_lathe.geometry import trim_at
    roof = Bezier(0,0,0,4,4,4,4,0)
    a,b = roof.point(.25),roof.point(.75)
    cutters = [Line(a[0],0,a[0],5),Line(b[0],0,b[0],5)]
    parts = trim_at(roof,cutters,*roof.point(.5))
    assert len(parts) == 2
    for actual, expected in zip(parts,[portion(roof,0,.25,None),portion(roof,.75,1,None)]):
        for point,known in zip(actual.points,expected.points):
            assert point == pytest.approx(known,abs=1e-9)


def test_coincident_cubic_lines_with_different_parameter_speeds():
    first = Bezier(0,0,.25,0,3.5,0,4,0,group="first")
    second = Bezier(4,0,3.9,0,.1,0,0,0,group="second")
    upper = [first,Line(4,0,4,2,group="first"),Line(4,2,0,2,group="first"),Line(0,2,0,0,group="first")]
    lower = [second,Line(0,0,0,-2,group="second"),Line(0,-2,4,-2,group="second"),Line(4,-2,4,0,group="second")]
    merged = boolean(upper+lower,"weld")
    assert len(ordered_wires(merged,1e-7)) == 1
    assert area(merged) == pytest.approx(16)
    assert not boolean(upper+lower,"intersect")
