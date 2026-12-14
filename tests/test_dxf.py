import ezdxf
import pytest

from cnc_lathe.dxf import read_lines, write_lines
from cnc_lathe.project import Line


def test_dxf_round_trip(tmp_path):
    path = tmp_path / "profile.dxf"
    lines = [Line(-1.75, 0.25, 1.125, 0.5)]
    write_lines(path, lines)
    assert read_lines(path, assume_inches=False, flip_y=False) == lines


def test_unitless_r12_polyline_requires_explicit_units_and_can_flip_y(tmp_path):
    path = tmp_path / "reference.dxf"
    drawing = ezdxf.new("R12")
    drawing.modelspace().add_polyline2d([(-2, -0.5), (0, -0.375), (2, -0.5)])
    drawing.saveas(path)
    with pytest.raises(ValueError, match="units are unspecified"):
        read_lines(path, assume_inches=False, flip_y=True)
    assert read_lines(path, assume_inches=True, flip_y=True) == [
        Line(-2, 0.5, 0, 0.375), Line(0, 0.375, 2, 0.5),
    ]


def test_curved_polyline_preserves_analytic_segment(tmp_path):
    path = tmp_path / "curve.dxf"
    drawing = ezdxf.new()
    drawing.units = ezdxf.units.IN
    drawing.modelspace().add_lwpolyline([(0, 0, 1), (2, 0, 0)], format="xyb")
    drawing.saveas(path)
    arc, = read_lines(path, assume_inches=True, flip_y=False)
    assert (arc.z1, arc.x1, arc.major, arc.sweep) == pytest.approx((1, 0, 1, 180))
    assert arc.bounds == pytest.approx((0, -1, 2, 0))
    mirrored, = read_lines(path, assume_inches=True, flip_y=True)
    assert mirrored.bounds == pytest.approx((0, 0, 2, 1))


def test_nested_block_transform_and_layer_inheritance(tmp_path):
    from cnc_lathe.dxf import read_drawing
    drawing = ezdxf.new()
    drawing.units = ezdxf.units.IN
    drawing.layers.new("Geometry")
    drawing.blocks.new("INNER").add_line((0,0),(2,0))
    drawing.blocks.new("OUTER").add_blockref("INNER",(1,0))
    drawing.modelspace().add_blockref("OUTER",(10,4),dxfattribs={"rotation":90,"layer":"Geometry"})
    path = tmp_path/"nested.dxf"
    drawing.saveas(path)
    entities,layers = read_drawing(path,assume_inches=False,flip_y=False)
    assert len(layers) == len(entities) == 1
    line, = entities
    assert line.layer == "Geometry"
    assert (line.z1,line.x1,line.z2,line.x2) == pytest.approx((10,5,10,7))


def test_quadratic_spline_is_elevated_exactly_and_mirrored_arc_is_oriented(tmp_path):
    from cnc_lathe.curves import Bezier, Curve
    drawing = ezdxf.new()
    drawing.units = ezdxf.units.IN
    drawing.modelspace().add_open_spline([(0,0),(2,4),(4,0)],degree=2)
    drawing.modelspace().add_arc((0,0),2,0,90,dxfattribs={"extrusion":(0,0,-1)})
    path = tmp_path/"curve.dxf"
    drawing.saveas(path)
    spline,arc = read_lines(path,assume_inches=False,flip_y=False)
    assert isinstance(spline,Bezier)
    assert spline.point(.5) == pytest.approx((2,2))
    assert isinstance(arc,Curve)
    assert arc.point(arc.start) == pytest.approx((-2,0))
    assert arc.point(arc.start+arc.sweep) == pytest.approx((0,2))
