import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from cnc_lathe.curves import Curve, arc_through
from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing, write_lines
from cnc_lathe.geometry import aligned, boolean, segments
from cnc_lathe.job import DATUMS, Job
from cnc_lathe.project import Dimension, Layer, Line, Project
from cnc_lathe.toolbar_inventory import TOOL_GROUPS
from cnc_lathe.workbench import vectors


@pytest.mark.parametrize("datum", DATUMS)
@pytest.mark.parametrize("offset", [False, True])
def test_all_datum_positions(datum, offset):
    x, y = DATUMS[datum]
    sheet = Job(width=24, height=8, datum=datum, use_offset=offset, offset_x=-2, offset_y=3).sheet
    assert sheet == (-24 * x + (2 if offset else 0), -8 * y - (3 if offset else 0))


def test_rect_rotates_around_entered_anchor_and_line_array_uses_copy_count():
    rect = vectors("rectangle_size", [], ["4", "5", "3", "2", "90"], [], 1)
    assert (rect[0].z1, rect[0].x1, rect[0].z2, rect[0].x2) == pytest.approx((4, 5, 4, 8))
    assert (rect[2].z1, rect[2].x1) == pytest.approx((2, 8))
    assert vectors("array", [], ["2", "1", "2"], [Line(0, 0, 1, 0)], 1) == [
        Line(2, 1, 3, 1), Line(4, 2, 5, 2)]


def test_three_point_arc_and_signed_bounds():
    arc = arc_through((1, 0), (0, -1), (-1, 0))
    assert (arc.z1, arc.x1, arc.major, arc.sweep) == pytest.approx((0, 0, 1, -180))
    assert arc.bounds == pytest.approx((-1, -1, 1, 0))
    with pytest.raises(ValueError, match="noncollinear"):
        arc_through((0, 0), (1, 0), (2, 0))


def test_layer_curve_dimension_native_and_dxf(tmp_path):
    outlines = Layer("Outline", locked=True, color="#1f4970", style="Dash")
    project = Project([Curve(2, 3, 4, 4, layer=outlines.name), Dimension(0, 0, 3, 4)],
                      layers=[Layer(), outlines], active_layer=outlines.name)
    path = tmp_path / "design.lathe.json"
    project.save(path)
    assert Project.load(path) == project
    assert Project.load(path).lines[1].length == 5
    export = tmp_path / "curve.dxf"
    write_lines(export, project.lines, project.layers)
    entities, layers = read_drawing(export, assume_inches=False, flip_y=False)
    assert entities[0] == project.lines[0]
    assert entities[1].offset == pytest.approx(project.lines[1].offset)
    assert layers == [outlines, Layer()]


def test_alignment_and_polygon_boolean_intersection():
    objects = [Line(1, 2, 3, 2), Line(6, 4, 9, 4)]
    assert aligned(objects, "align_right", (0, 0, 20, 20)) == [Line(7, 2, 9, 2), objects[1]]
    first = segments([(0, 0), (2, 0), (2, 2), (0, 2)], True)
    other = segments([(1, 1), (3, 1), (3, 3), (1, 3)], True)
    overlap = boolean(first + other, "intersect")
    assert len(overlap) == 4
    assert math.isclose(sum(math.hypot(e.z2 - e.z1, e.x2 - e.x1) for e in overlap), 4)


def test_toolbar_count_and_layer_lock_history(tmp_path):
    assert [len(commands) for commands in TOOL_GROUPS.values()] == [11, 16, 6, 22, 12, 6]
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "interface.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.project.lines.append(Line(0, 0, 2, 1))
    window.activate()
    layer = window.layers.topLevelItem(0)
    layer.setCheckState(2, Qt.CheckState.Checked)
    app.processEvents()
    item = window.canvas.items[0]
    assert not item.flags() & item.GraphicsItemFlag.ItemIsSelectable
    assert not window.actions["line"].isEnabled()
    window.undo()
    assert window.actions["circle"].isEnabled()
    window.edit_vectors("circle")
    window.apply_vectors()
    assert isinstance(window.project.lines[-1], Curve)
    window.canvas.items[1].setSelected(True)
    assert window.selection_label.text() == "Circle"
    app.processEvents()
    window.dirty = False
    window.close()

def test_dimension_label_does_not_expand_drawing_bounds(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "dimensions.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.project.lines.append(Dimension(-8, 0, 8, 0))
    window.activate()
    app.processEvents()
    assert window.canvas.drawing_bounds().width() == pytest.approx(window.project.job.width)
    window.close()
