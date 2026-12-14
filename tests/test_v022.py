import subprocess
import sys

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QToolButton

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_lines, write_lines
from cnc_lathe.geometry import extend_line, join_pair, move, segments, trim_to_boundary
from cnc_lathe.project import Line, Project
from cnc_lathe.recovery import Recovery


def test_recovery_snapshot_excludes_live_owner_and_recovers_after_process_exit(tmp_path):
    code = """
import os, sys
from cnc_lathe.project import Line, Project
from cnc_lathe.recovery import Recovery
recovery = Recovery(sys.argv[1])
recovery.write(Project([Line(0, 0, 3, 4)]))
print(recovery.path.name, flush=True)
sys.stdin.readline()
os._exit(17)
"""
    reader = Recovery(tmp_path)
    with subprocess.Popen([sys.executable, "-c", code, str(tmp_path)], text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        name = child.stdout.readline().strip()
        try:
            assert name
            assert list(reader.available()) == []
        finally:
            child.stdin.write("\n")
            child.stdin.flush()
            assert child.wait(timeout=10) == 17
    assert list(reader.available()) == [tmp_path / name]
    assert reader.restore(tmp_path / name) == Project([Line(0, 0, 3, 4)])
    reader.clear()
    assert list(tmp_path.iterdir()) == []


def test_graphical_bezier_creation_undo_and_autosave(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, tmp_path / "snapshots")
    window.show()
    window.activate()
    app.processEvents()
    QTest.mouseClick(window.tools.findChild(QToolButton, "spline"), Qt.MouseButton.LeftButton)
    assert window.precision.tool == "spline"
    apply = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
    curve = Bezier(0, 0, 1, 2, 3, 2, 4, 0)
    assert window.project.lines == [curve]
    assert curve.point(.5) == (2, 1.5)
    assert curve.bounds == (0, 0, 4, 1.5)
    assert move(curve, 2, 3).point(.5) == (4, 4.5)
    window.autosave()
    assert Project.load(window.recovery.path) == window.project
    window.undo()
    assert window.project.lines == []
    window.redo()
    assert window.project.lines == [curve]
    window.dirty = False
    window.close()
    assert not window.recovery.path.exists()


def test_exact_bezier_dxf_round_trip(tmp_path):
    arc = Bezier(0, 0, 2, 4, 3, -5, 6, 0)
    path = tmp_path / "spline.dxf"
    write_lines(path, [arc])
    assert read_lines(path, assume_inches=False, flip_y=False) == [arc]


@pytest.mark.parametrize("method", ["join_straight", "join_curve", "join_move"])
def test_joins_make_known_connection(method):
    a, b = Line(0, 0, 2, 0), Line(4, 2, 4, 5)
    result = join_pair(a, b, method)
    assert (result[0].z2, result[0].x2) == (result[1].z1, result[1].x1)
    if method == "join_move":
        assert (result[0].z2, result[0].x2) == (3, 1)
    elif method == "join_curve":
        assert result[1].c1y == 0
        assert result[1].c2x == 4


def test_trim_to_boundary_and_extend():
    box = segments([(0, 0), (4, 0), (4, 4), (0, 4)], True)
    crossing = Line(-2, 1, 5, 1)
    assert trim_to_boundary(box + [crossing]) == box + [Line(0, 1, 4, 1)]
    assert extend_line(Line(0, 0, 3, 4), 5, 1) == Line(0, 0, 6, 8)
    assert extend_line(Line(0, 0, 3, 4), 5, 0) == Line(-3, -4, 3, 4)


def test_fillet_chamfer_and_rectangular_boundary():
    from cnc_lathe.geometry import bounding_outline, corner

    first, second = Line(-3, 0, 0, 0), Line(0, 0, 0, 3)
    trimmed, arc, outgoing = corner(first, second, 1)
    assert (arc.z1, arc.x1, arc.major) == pytest.approx((-1, 1, 1))
    assert arc.point(arc.start) == pytest.approx((trimmed.z2, trimmed.x2))
    assert arc.point(arc.start + arc.sweep) == pytest.approx((outgoing.z1, outgoing.x1))
    assert corner(first, second, 1, chamfer=True)[1] == Line(-1, 0, 0, 1)
    assert bounding_outline([first, second], "Drawing") == segments([(-3, 0), (0, 0), (0, 3), (-3, 3)], True)


def test_fit_open_chain_and_equal_arc_length_copies():
    from cnc_lathe.curves import Curve
    from cnc_lathe.geometry import fit_open_chain, path_copies

    line = Line(-1, 0, 1, 0)
    pieces = fit_open_chain(segments([(0, 0), (1, 2), (3, 3)]))
    assert pieces[0].point(0) == (0, 0)
    assert pieces[0].point(1) == pieces[1].point(0) == (1, 2)
    assert pieces[1].point(1) == (3, 3)
    on_line = path_copies([line, Line(0, 0, 0, 4)], 3, True)
    assert (on_line[1].z1, on_line[1].x1, on_line[1].z2, on_line[1].x2) == pytest.approx((0, 1, 0, 3))
    on_circle = path_copies([line, Curve(0, 0, 2, 2)], 4, False)
    assert len(on_circle) == 4
    assert (on_circle[1].z1, on_circle[1].x1) == pytest.approx((-1, 2))


def test_reference_crop_and_text_outline_persist(tmp_path):
    from PySide6.QtGui import QColor, QImage
    from cnc_lathe.lettering import Lettering, outlined
    from cnc_lathe.reference_image import ReferenceImage, crop_image, image_to_png, load_image, trace_image

    app = QApplication.instance() or QApplication([])
    image = QImage(4, 4, QImage.Format.Format_RGBA8888)
    image.fill(QColor("white"))
    image.setPixelColor(1, 1, QColor("black"))
    reference = ReferenceImage(0, 4, 4, 4, image_to_png(image))
    cropped = crop_image(reference, 1, 1, 2, 2)
    assert (cropped.z1, cropped.x1, cropped.width, cropped.height) == (1, 3, 2, 2)
    assert load_image(cropped).pixelColor(0, 0) == QColor("black")
    assert len(trace_image(cropped)) >= 4
    lettering = Lettering(1, 2, "CAD", .5, width_limit=.75)
    assert outlined(lettering)
    assert lettering.bounds[2] - lettering.bounds[0] == pytest.approx(.75)
    project = Project([cropped, lettering])
    path = tmp_path / "assets.lathe.json"
    project.save(path)
    assert Project.load(path) == project
    assert app is not None


def test_group_selection_and_clipboard_preserve_distinct_group_identity(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "groups.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, tmp_path / "recovery")
    window.project = Project([Line(0, 0, 2, 0), Line(2, 0, 2, 2)])
    window.activate()
    window.canvas.items[0].setSelected(True)
    window.canvas.items[1].setSelected(True)
    window.group_selection()
    window.canvas.items[0].setSelected(True)
    assert window.selection == [0, 1]
    window.copy_lines()
    window.paste_lines()
    first, _, third, fourth = window.project.lines
    assert third.group == fourth.group != first.group
    window.dirty = False
    window.close()
    assert app is not None


@pytest.mark.parametrize(("command", "expected"), [
    ("center_job", ((3, 4, 5, 4), (7, 6, 9, 6))),
    ("center_job_x", ((3, 0, 5, 0), (7, 2, 9, 2))),
    ("center_job_y", ((0, 4, 2, 4), (4, 6, 6, 6))),
    ("align", ((0, 0, 2, 0), (0, 2, 2, 2))),
    ("align_right", ((4, 0, 6, 0), (4, 2, 6, 2))),
    ("align_top", ((0, 2, 2, 2), (4, 2, 6, 2))),
    ("align_bottom", ((0, 0, 2, 0), (4, 0, 6, 0))),
    ("align_centers", ((2, 1, 4, 1), (2, 1, 4, 1))),
    ("align_x", ((2, 0, 4, 0), (2, 2, 4, 2))),
    ("align_y", ((0, 1, 2, 1), (4, 1, 6, 1))),
])
def test_each_two_entity_alignment(command, expected):
    from cnc_lathe.geometry import aligned
    assert aligned([Line(0, 0, 2, 0), Line(4, 2, 6, 2)], command, (0, 0, 12, 10)) == [Line(*values) for values in expected]


@pytest.mark.parametrize(("axis", "command"), [(0, "distribute"), (1, "distribute_y")])
def test_equal_center_distribution(axis, command):
    from cnc_lathe.geometry import aligned, bounds
    entities = [Line(0, 0, 1, 1), Line(3, 3, 4, 4), Line(8, 8, 9, 9)]
    adjusted = aligned(entities, command, (0, 0, 12, 10))
    assert bounds(adjusted[1])[axis] == 4
    assert bounds(adjusted[1])[1-axis] == 3


def test_texture_shear_and_trim_known_geometry():
    from cnc_lathe.geometry import shear, trim_at, vector_texture
    boundary = segments([(0, 0), (4, 0), (4, 4), (0, 4)], True)
    texture = vector_texture(boundary, 1, 0, "Drawing")
    assert {edge.x1 for edge in texture} == {0, 1, 2, 3, 4}
    assert all(sorted((edge.z1, edge.z2)) == [0, 4] for edge in texture)
    assert shear(Line(0, 0, 1, 2), 2) == Line(0, 0, 5, 2)
    edge = Line(0, 0, 4, 0)
    cutters = [Line(1, -2, 1, 2), Line(3, -2, 3, 2)]
    assert trim_at(edge, cutters, 2, 0) == [Line(0, 0, 1, 0), Line(3, 0, 4, 0)]


def test_plate_layout_nesting_and_tolerance_join():
    from cnc_lathe.geometry import bounds, join_open_edges, nest_rectangular
    from cnc_lathe.lettering import Lettering
    from cnc_lathe.workbench import vectors
    assert join_open_edges([Line(0, 0, 3, 0), Line(3.02, 0, 6, 0)], .03) == [
        Line(0, 0, 3.01, 0), Line(3.01, 0, 6, 0)]
    plates = vectors("plates", [], ["3", "2", "2", "1", ".25", "Test"], [], 1)
    assert [item.text for item in plates if isinstance(item, Lettering)] == ["Test 1", "Test 2"]
    placed = nest_rectangular([Line(0, 0, 2, 2), Line(0, 0, 2, 2)], (4, 5, 6, 4), .25)
    a, b = map(bounds, placed)
    assert a[2]+.25 == b[0]
    assert a[:2] == (4.25, 5.25)


def test_fit_text_preserves_circular_guide_placement():
    from cnc_lathe.curves import Curve
    from cnc_lathe.lettering import Lettering, fit_lettering
    guide = Curve(0, 0, 2, 2, start=90, sweep=45)
    result = fit_lettering(Lettering(0, 0, "CAD", .2), guide)
    assert (result.z1, result.x1, result.rotation, result.curve_radius) == pytest.approx((0, 2, 180, 2))
    assert result.curvature == 45


def test_every_toolbar_command_connects_to_a_registered_action(tmp_path):
    from cnc_lathe.toolbar_inventory import TOOL_GROUPS
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path / "inventory.ini"), QSettings.Format.IniFormat))
    for items in TOOL_GROUPS.values():
        for key, _ in items:
            assert key in window.actions
            assert window.tools.findChild(QToolButton, key).defaultAction() is not None
    window.close()
    assert app is not None


def test_measure_curve_and_merge_dxf_layers():
    from math import pi
    from cnc_lathe.curves import Curve
    from cnc_lathe.dxf import merge_layers
    from cnc_lathe.geometry import entity_length
    from cnc_lathe.project import Layer
    assert entity_length(Curve(0, 0, 3, 3, sweep=-180)) == pytest.approx(3*pi)
    assert entity_length(Bezier(0, 0, 1, 0, 2, 0, 3, 0)) == pytest.approx(3)
    old = Project([Line(0, 0, 2, 2)], layers=[Layer(locked=True)])
    drawing = merge_layers(old, [Line(1, 1, 4, 4)], [Layer()])
    assert drawing.layers == [Layer(locked=True), Layer("Drawing (2)")]
    assert drawing.lines[0] == old.lines[0]
    assert drawing.lines[1].layer == "Drawing (2)"


def test_interactive_move_and_trim_use_canvas_picks(tmp_path):
    from PySide6.QtCore import QPointF
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path / "canvas.ini"), QSettings.Format.IniFormat))
    window.show()
    window.project = Project([Line(-4, 0, 4, 0), Line(-1, -2, -1, 2), Line(2, -2, 2, 2)])
    window.activate()
    app.processEvents()
    mouse = Qt.MouseButton.LeftButton
    canvas = window.canvas
    QTest.mouseClick(window.tools.findChild(QToolButton, "trim"), mouse)
    QTest.mouseClick(canvas.viewport(), mouse, pos=canvas.mapFromScene(QPointF(0, 0)))
    assert window.project.lines[:2] == [Line(-4, 0, -1, 0), Line(2, 0, 4, 0)]
    window.undo()
    window.canvas.items[0].setSelected(True)
    QTest.mouseClick(window.tools.findChild(QToolButton, "interactive"), mouse)
    start, end = [canvas.mapFromScene(QPointF(x, -y)) for x, y in ((0, 0), (1, 1))]
    a, b = canvas.mapToScene(start), canvas.mapToScene(end)
    QTest.mouseClick(canvas.viewport(), mouse, pos=start)
    QTest.mouseMove(canvas.viewport(), end)
    assert canvas.preview
    QTest.mouseClick(canvas.viewport(), mouse, pos=end)
    dx, dy = b.x()-a.x(), a.y()-b.y()
    assert window.project.lines[0] == Line(-4+dx, dy, 4+dx, dy)
    window.dirty = False
    window.close()


def test_radial_diameter_and_angular_dimensions_round_trip(tmp_path):
    from cnc_lathe.project import Dimension
    annotations = [
        Dimension(1, 2, 4, 2, mode="radius"),
        Dimension(1, 2, 4, 2, mode="diameter"),
        Dimension(4, 2, 1, 5, mode="angular", offset=1.5, vertex=(1, 2)),
    ]
    path = tmp_path / "annotation.dxf"
    write_lines(path, annotations)
    restored = read_lines(path, assume_inches=False, flip_y=False)
    assert [item.mode for item in restored] == ["radius", "diameter", "angular"]
    assert [item.measurement for item in restored] == pytest.approx([3, 6, 90])
    assert restored[-1].offset == pytest.approx(1.5)


@pytest.mark.parametrize(("key", "expected_count", "extent"), [
    ("circle", 1, (-1, -1, 1, 1)),
    ("ellipse", 1, (-2, -1, 2, 1)),
    ("arc", 1, (0, 0, 1, 1)),
    ("rectangle", 4, (0, 0, 2, 1)),
    ("polygon", 6, (-1, -.866025403784, 1, .866025403784)),
    ("line", 1, (0, 0, 1, 0)),
    ("spline", 1, (0, 0, 4, 1.5)),
    ("dimension", 1, (0, 0, 2, 0)),
    ("star", 10, (-1.90211303259, -1.61803398875, 1.90211303259, 2)),
])
def test_creation_toolbar_and_apply_output(key, expected_count, extent, tmp_path):
    from cnc_lathe.geometry import bounds
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "creation.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.show()
    window.activate()
    app.processEvents()
    button = window.tools.findChild(QToolButton, key)
    window.tools.ensureWidgetVisible(button)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton, pos=button.rect().topLeft() + button.rect().center()/2)
    editor = window.precision
    assert editor is not None
    apply = next(button for button in editor.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
    assert len(window.project.lines) == expected_count
    boxes = [bounds(entity) for entity in window.project.lines]
    actual = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    assert actual == pytest.approx(extent, abs=1e-9)
    window.dirty = False
    window.close()


@pytest.mark.parametrize(("key", "start", "end"), [
    ("move", (2, 0), (4, 1)),
    ("rotate", (0, 1), (-1, 3)),
    ("scale", (2, 0), (6, 2)),
    ("distort", (1, 0), (3.25, 1)),
    ("extend", (1, 0), (3.22360679775, 1.11180339887)),
])
def test_modify_toolbar_and_apply_output(key, start, end, tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "transform.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.show()
    window.project = Project([Line(1, 0, 3, 1)])
    window.activate()
    app.processEvents()
    window.canvas.items[0].setSelected(True)
    button = window.tools.findChild(QToolButton, key)
    window.tools.ensureWidgetVisible(button)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert window.precision.tool == key
    apply = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
    line, = window.project.lines
    assert (line.z1, line.x1) == pytest.approx(start)
    assert (line.z2, line.x2) == pytest.approx(end)
    window.undo()
    assert window.project.lines == [Line(1, 0, 3, 1)]
    window.dirty = False
    window.close()


def test_appearance_undo_and_dxf_round_trip(tmp_path):
    from cnc_lathe.appearance import Appearance
    from cnc_lathe.project import Layer
    from cnc_lathe.dxf import read_drawing
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path / "appearance.ini"), QSettings.Format.IniFormat))
    window.project = Project([Line(0, 0, 2, 1)], layers=[Layer(weight=25)])
    window.activate()
    window.canvas.items[0].setSelected(True)
    window.apply_appearance(Appearance("#124374", "Dash", 35))
    assert window.canvas.items[0].pen().widthF() == pytest.approx(35*96/2540)
    path = tmp_path / "styled.dxf"
    write_lines(path, window.project.lines, window.project.layers)
    assert read_drawing(path, assume_inches=False, flip_y=False) == (window.project.lines, window.project.layers)
    window.undo()
    assert window.project.lines[0].appearance == Appearance()
    window.dirty = False
    window.close()
    assert app is not None


def test_node_drag_updates_bezier_control_geometry(tmp_path):
    from PySide6.QtCore import QPointF
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path / "nodes.ini"), QSettings.Format.IniFormat))
    window.show()
    window.project = Project([Bezier(0, 0, 1, 2, 3, 2, 4, 0)])
    window.activate()
    app.processEvents()
    window.canvas.items[0].setSelected(True)
    QTest.mouseClick(window.tools.findChild(QToolButton, "nodes"), Qt.MouseButton.LeftButton)
    canvas = window.canvas
    source = canvas.mapFromScene(QPointF(1, -2))
    destination = canvas.mapFromScene(QPointF(2, -3))
    applied = canvas.mapToScene(destination)
    QTest.mousePress(canvas.viewport(), Qt.MouseButton.LeftButton, pos=source)
    QTest.mouseMove(canvas.viewport(), destination)
    QTest.mouseRelease(canvas.viewport(), Qt.MouseButton.LeftButton, pos=destination)
    curve, = window.project.lines
    assert (curve.c1x, curve.c1y) == (applied.x(), -applied.y())
    assert curve.c2x == 3
    window.dirty = False
    window.close()


def test_file_commands_save_open_copy_cut_paste_undo_redo(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "files.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings, tmp_path / "snapshots")
    window.show()
    selected = tmp_path / "created.lathe.json"
    source = Line(0, 0, 3, 2)
    mouse = Qt.MouseButton.LeftButton

    def click(key):
        button = window.tools.findChild(QToolButton, key)
        assert button is not None and button.isEnabled()
        QTest.mouseClick(button, mouse)

    window.new_project()
    window.setup_page.commit()
    app.processEvents()
    window.change_lines([source])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(selected), ""))
    click("save")
    assert Project.load(selected).lines == [source]
    window.canvas.items[0].setSelected(True)
    click("copy")
    assert window.clipboard == [source]
    click("cut")
    assert window.project.lines == []
    click("paste")
    assert window.project.lines == [source]
    click("undo")
    assert not window.project.lines
    click("redo")
    assert window.project.lines == [source]
    window.dirty = False
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(selected), ""))
    click("open")
    assert window.project.lines == [source] and not window.dirty
    window.close()


def test_empty_dxf_layers_preserve_style_and_lock(tmp_path):
    from cnc_lathe.dxf import read_drawing
    from cnc_lathe.project import Layer
    path = tmp_path / "empty-layer.dxf"
    empty = Layer("Empty", locked=True, color="#372413", style="Dot", weight=18)
    write_lines(path, [Line(0, 0, 1, 2)], [Layer(), empty])
    _, layers = read_drawing(path, assume_inches=False, flip_y=False)
    assert layers == [Layer(), empty]


def test_all_normal_and_disabled_icons_have_visible_pixels(tmp_path):
    from PySide6.QtGui import QIcon
    from cnc_lathe.icons import tool_icon
    from cnc_lathe.toolbar_inventory import TOOL_GROUPS
    app = QApplication.instance() or QApplication([])
    for commands in TOOL_GROUPS.values():
        for key, _ in commands:
            for mode in (QIcon.Mode.Normal, QIcon.Mode.Disabled):
                image = tool_icon(key).pixmap(24, 24, mode).toImage()
                assert not image.isNull()
                assert any(image.pixelColor(x, y).alpha() for y in range(image.height()) for x in range(image.width())), key
    assert app is not None


def test_circle_boolean_and_ellipse_shear_preserve_analytic_curves():
    from cnc_lathe.curves import Curve
    from cnc_lathe.geometry import boolean, shear
    a, b = Curve(0, 0, 2, 2), Curve(2, 0, 2, 2)
    united = boolean([a, b], "weld")
    overlap = boolean([a, b], "intersect")
    difference = boolean([a, b], "subtract")
    assert all(isinstance(edge, Curve) for edge in united + overlap + difference)
    assert [edge.sweep for edge in united] == pytest.approx([240, 240])
    assert [edge.sweep for edge in overlap] == pytest.approx([120, 120])
    assert [edge.sweep for edge in difference] == pytest.approx([240, -120])
    for left, right in (united, overlap, difference):
        assert left.point(left.start+left.sweep) == pytest.approx(right.point(right.start))
    ellipse = Curve(2, 1, 5, 2, rotation=23, start=27, sweep=134)
    skewed = shear(ellipse, .8)
    for proportion in (0, .25, .5, 1):
        x, y = ellipse.point(ellipse.start+ellipse.sweep*proportion)
        assert skewed.point(skewed.start+skewed.sweep*proportion) == pytest.approx((x+.8*y, y))


def test_group_alignment_and_composite_polyline_exchange(tmp_path):
    from dataclasses import replace
    import ezdxf
    from cnc_lathe.dxf import read_drawing
    from cnc_lathe.geometry import aligned, group_bounds
    polygon = [replace(edge, group="profile") for edge in segments([(1,1),(4,1),(4,3),(1,3)], True)]
    result = aligned(polygon, "center_job", (0,0,20,20))
    assert group_bounds(result) == (8.5, 9, 11.5, 11)
    assert all(edge.group == "profile" for edge in result)
    path = tmp_path / "profile.dxf"
    write_lines(path, result)
    assert [entity.dxftype() for entity in ezdxf.readfile(path).modelspace()] == ["LWPOLYLINE"]
    entities, _ = read_drawing(path, assume_inches=False, flip_y=False)
    assert len(entities) == 4 and len({edge.group for edge in entities}) == 1
    assert entities[0].group is not None
    assert group_bounds(entities) == group_bounds(result)


def test_rounded_and_chamfered_rectangle_around_center():
    from cnc_lathe.curves import Curve
    from cnc_lathe.geometry import group_bounds, rectangle_outline
    from cnc_lathe.workbench import vectors
    rounded = vectors("rectangle_size", [], ["3","3","4","2","90","Center","Round","0.25"], [], 1)
    assert len(rounded) == 8
    assert sum(isinstance(entity, Curve) and entity.major == .25 for entity in rounded) == 4
    assert group_bounds(rounded) == pytest.approx((2, 1, 4, 5))
    chamfered = rectangle_outline(4, 2, .25, "Chamfer")
    assert len(chamfered) == 8 and all(isinstance(edge, Line) for edge in chamfered)


def test_rounded_rectangle_dxf_polyline_retains_true_arc_edges(tmp_path):
    from dataclasses import replace
    import ezdxf
    from cnc_lathe.curves import Curve
    from cnc_lathe.dxf import read_drawing
    from cnc_lathe.geometry import group_bounds, rectangle_outline
    original = [replace(edge, group="rounded") for edge in rectangle_outline(5, 2, .25, "Round")]
    path = tmp_path / "rounded.dxf"
    write_lines(path, original)
    wire, = ezdxf.readfile(path).modelspace()
    assert wire.dxftype() == "LWPOLYLINE" and wire.closed
    restored, _ = read_drawing(path, assume_inches=False, flip_y=False)
    arcs = [edge for edge in restored if isinstance(edge, Curve)]
    assert len(arcs) == 4
    assert [value for arc in arcs for value in (arc.major, arc.sweep)] == pytest.approx([.25,90]*4)
    assert group_bounds(restored) == pytest.approx((0,0,5,2))


def test_validate_reports_duplicate_curves_and_crossing_edges():
    from cnc_lathe.curves import Curve
    from cnc_lathe.geometry import validate_geometry
    duplicate = Curve(12, 10, 1, 1)
    report = validate_geometry([Line(0,0,4,0), Line(2,-1,2,1), duplicate, duplicate])
    assert report == {"duplicates": 1, "open_ends": 4, "branch_points": 0,
                      "crossings": 1, "overlaps": 0, "nonstraight": 2}


def test_selected_mirror_offset_polar_array_and_twelve_alignment_menu_actions(tmp_path):
    from PySide6.QtWidgets import QMenu
    from cnc_lathe.toolbar_inventory import TOOL_GROUPS

    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "layout-tools.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.show()
    initial = Line(1, 1, 3, 1)
    window.project = Project([initial])
    window.activate()
    app.processEvents()
    mouse = Qt.MouseButton.LeftButton

    def choose(key):
        button = window.tools.findChild(QToolButton, key)
        window.tools.ensureWidgetVisible(button)
        QTest.mouseClick(button, mouse)

    window.canvas.items[0].setSelected(True)
    choose("mirror")
    assert window.project.lines == [Line(1, -1, 3, -1)]
    window.undo()
    window.canvas.items[0].setSelected(True)
    choose("offset")
    assert window.precision.tool == "offset"
    apply = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, mouse)
    assert window.project.lines == [initial, Line(1, 1.125, 3, 1.125)]
    window.undo()
    window.canvas.items[0].setSelected(True)
    choose("polar_array")
    assert window.precision.tool == "polar_array"
    for field, value in zip(window.precision.fields, ("90", "2")):
        field.setText(value)
    apply = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, mouse)
    assert len(window.project.lines) == 3
    last = window.project.lines[-1]
    assert (last.z1, last.x1, last.z2, last.x2) == pytest.approx((-1,-1,-3,-1))
    align = next(menu for menu in window.findChildren(QMenu) if menu.title() == "Alignment")
    assert [action.text() for action in align.actions()] == [label for _, label in TOOL_GROUPS["Align Objects"]]
    window.dirty = False
    window.close()


@pytest.mark.parametrize(("command", "expected_area"), [("weld", 7), ("subtract", 3), ("intersect", 1)])
def test_polygon_boolean_area(command, expected_area):
    from shapely.geometry import Polygon
    from cnc_lathe.geometry import boolean, closed_loops
    a = segments([(0,0),(2,0),(2,2),(0,2)], True)
    b = segments([(1,1),(3,1),(3,3),(1,3)], True)
    assert sum(Polygon(loop).area for loop in closed_loops(boolean(a+b, command))) == expected_area


def test_grouped_polygon_offset_preserves_corners_and_curved_offset_keeps_original():
    from dataclasses import replace
    from cnc_lathe.geometry import group_bounds, offset_entities
    profile = [replace(edge, group="boundary") for edge in segments([(0,0),(4,0),(4,4),(0,4)], True)]
    inner = offset_entities(profile, 1, .001)
    assert len(inner) == 4
    assert group_bounds(inner) == (1,1,3,3)
    ellipse = Curve(0,0,4,2)
    output = offset_entities([ellipse], .125, .01)
    assert len(output) > 8
    assert group_bounds(output) == pytest.approx((-3.875,-1.875,3.875,1.875), abs=.03)
    assert ellipse.bounds == (-4,-2,4,2)


def test_graphical_project_recovery_opens_copy_without_overwriting_original(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    app = QApplication.instance() or QApplication([])
    original = tmp_path / "saved.lathe.json"
    before = Project([Line(0,0,1,0)])
    before.save(original)
    pending = Project([Line(0,0,4,0)])
    previous = Recovery(tmp_path / "snapshots")
    previous.write(pending)
    previous.lock.unlock()
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: (args[3][0], True))
    window = MainWindow(QSettings(str(tmp_path/"recover.ini"), QSettings.Format.IniFormat), previous.directory)
    assert window.offer_recovery(startup=True)
    assert window.active and window.dirty and window.path is None and window.project == pending
    assert Project.load(original) == before
    window.dirty = False
    window.close()
    assert app is not None


@pytest.mark.parametrize(("key", "expected"), [
    ("text", 1), ("boxed_text", 1), ("plates", 30), ("texture", 23),
])
def test_selected_drawing_panels_commit_through_real_toolbar(key, expected, tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path/"panels.ini"), QSettings.Format.IniFormat))
    window.show()
    if key == "texture":
        window.project = Project(segments([(0,0),(2,0),(2,2),(0,2)], True))
    window.activate()
    app.processEvents()
    prior = len(window.project.lines)
    for item in window.canvas.items:
        item.setSelected(True)
    button = window.tools.findChild(QToolButton, key)
    window.tools.ensureWidgetVisible(button)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert window.precision.tool == key
    apply = next(button for button in window.precision.findChildren(QPushButton) if button.text() == "Apply")
    QTest.mouseClick(apply, Qt.MouseButton.LeftButton)
    assert len(window.project.lines)-prior == expected
    window.dirty = False
    window.close()


def test_linked_dimensions_update_after_source_changes_and_persist(tmp_path):
    from dataclasses import replace
    from cnc_lathe.project import Dimension
    source = Line(0,0,3,4,uid="edge")
    curve = Curve(0,0,2,2,uid="curve")
    linear = Dimension(0,0,1,0,source_uid="edge")
    diameter = Dimension(0,0,1,0,mode="diameter",source_uid="curve")
    project = Project([source, curve, linear, diameter])
    assert [entity.measurement for entity in project.lines[2:]] == [5,4]
    modified = replace(project, lines=[replace(source,z2=0,x2=8), replace(curve,major=3,minor=3), linear, diameter])
    assert [entity.measurement for entity in modified.lines[2:]] == [8,6]
    path = tmp_path/"linked.lathe.json"
    modified.save(path)
    assert Project.load(path) == modified
    detached = replace(modified, lines=modified.lines[1:])
    assert detached.lines[1].source_uid is None and detached.lines[1].measurement == 8


def test_copy_of_a_linked_pair_uses_the_copied_source(tmp_path):
    from cnc_lathe.project import Dimension
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path/"links.ini"), QSettings.Format.IniFormat))
    window.project = Project([Line(0,0,4,0,uid="edge"), Dimension(0,0,1,0,source_uid="edge")])
    window.activate()
    window.canvas.items[0].setSelected(True)
    window.canvas.items[1].setSelected(True)
    window.copy_lines()
    window.paste_lines()
    old, _, clone, cloned_dimension = window.project.lines
    assert clone.uid != old.uid
    assert cloned_dimension.source_uid == clone.uid
    window.dirty = False
    window.close()
    assert app is not None


@pytest.mark.parametrize("flipped", [False, True])
def test_dxf_image_sidecar_preserves_orthogonal_placement(tmp_path, flipped):
    from PySide6.QtGui import QColor, QImage
    from cnc_lathe.reference_image import ReferenceImage, image_to_png
    bitmap = QImage(16, 24, QImage.Format.Format_RGB32)
    bitmap.fill(QColor("indigo"))
    model = ReferenceImage(3,4,2,5,image_to_png(bitmap),rotation=32,flipped=flipped)
    path = tmp_path/"placed.dxf"
    write_lines(path, [model])
    assert len(list((tmp_path/"placed-images").glob("*.png"))) == 1
    read, = read_lines(path, assume_inches=False, flip_y=False)
    assert read.flipped is flipped
    for u,v in ((0,0),(1,0),(0,1),(1,1)):
        assert read.point(u,v) == pytest.approx(model.point(u,v))


def test_trim_ellipse_and_circle_crossings_preserves_analytic_arcs():
    from cnc_lathe.geometry import trim_at
    full = Curve(0,0,4,2)
    through_center = Line(-5,0,5,0)
    remaining, = trim_at(full,[through_center],0,2)
    assert (remaining.major,remaining.minor,remaining.start,remaining.sweep) == pytest.approx((4,2,180,180))
    first = Curve(0,0,2,2)
    second = Curve(2,0,2,2)
    kept, = trim_at(first,[second],2,0)
    assert kept.sweep == pytest.approx(240)
    assert kept.major == 2


def test_mixed_boolean_keeps_semicircle_and_exact_straight_edge():
    from dataclasses import replace
    from cnc_lathe.geometry import boolean
    disc = Curve(0,0,2,2)
    rectangle = [replace(edge,group="clip") for edge in segments([(0,-3),(3,-3),(3,3),(0,3)], True)]
    result = boolean([disc, *rectangle], "intersect")
    arcs = [edge for edge in result if isinstance(edge, Curve)]
    straight = [edge for edge in result if isinstance(edge, Line)]
    assert len(straight) == 1 and sum(a.sweep for a in arcs) == pytest.approx(180)
    assert (straight[0].z1,straight[0].x1,straight[0].z2,straight[0].x2) == pytest.approx((0,2,0,-2))
    assert all(edge.major == 2 for edge in arcs)
