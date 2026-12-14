"""Graphical CAD workflow and inch-based offline turning regressions."""
import os
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QToolButton

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.desktop import MainWindow
from cnc_lathe.geometry import group_bounds
from cnc_lathe.job import Job
from cnc_lathe.machining import (
    DIRECTIONS, OPERATIONS, Machining, Operation, Setup, Stock, Tool,
    generate, ordered_profile, profile_stamp,
)
from cnc_lathe.machining_panel import StockDialog, ToolDialog
from cnc_lathe.project import Layer, Line, Machine, Project


@pytest.fixture
def desktop(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(QSettings(str(tmp_path/"settings.ini"), QSettings.Format.IniFormat))
    window.project = Project(job=Job(width=12, height=8))
    window.show()
    window.activate()
    app.processEvents()
    yield window
    window.dirty = False
    window.close()


def position(window, x, y):
    return window.canvas.mapFromScene(QPointF(x, -y))


def click(window, x, y):
    QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=position(window, x, y))


def button(widget, text):
    return next(item for item in widget.findChildren(QPushButton) if item.text() == text)


@pytest.mark.parametrize(("name", "points", "count"), (
    ("line", ((2, 2), (5, 3)), 1),
    ("polyline", ((2, 2), (5, 3), (6, 2)), 2),
    ("rectangle", ((2, 2), (5, 3)), 4),
    ("rectangle_size", ((2, 2), (5, 3)), 4),
    ("square", ((2, 2), (5, 3)), 4),
    ("circle", ((2, 2), (5, 3)), 1),
    ("ellipse", ((2, 2), (5, 3)), 1),
    ("polygon", ((2, 2), (5, 3)), 6),
    ("star", ((2, 2), (5, 3)), 10),
    ("arc", ((2, 2), (4, 4), (6, 2)), 1),
    ("spline", ((2, 2), (3, 4), (5, 4), (6, 2)), 1),
))
def test_canvas_creation_and_handles(desktop, name, points, count):
    window = desktop
    window.snap = True
    window.snap_pitch = 1
    tool = window.tools.findChild(QToolButton, name)
    if tool:
        QTest.mouseClick(tool, Qt.MouseButton.LeftButton)
    else:
        window.actions[name].trigger()
    assert window.canvas.click_drawing
    click(window, *points[0])
    QTest.mouseMove(window.canvas.viewport(), position(window, 7, 5))
    QTest.mouseMove(window.canvas.viewport(), position(window, *points[1]))
    assert window.canvas.preview and "in" in window.canvas.preview_label
    for point in points[1:]:
        click(window, *point)
    if name == "polyline":
        QTest.keyClick(window.canvas, Qt.Key.Key_Return)
    assert window.precision is None
    assert len(window.project.lines) == count
    original = tuple(window.project.lines)
    window.canvas.items[0].setSelected(True)
    handles = window.canvas.selection_handles()
    window.snap = False
    handle = handles[1]
    other = handles[2]
    target = tuple(b+(a-b)*1.3 for a, b in zip(handle, other))
    viewport = window.canvas.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=position(window, *handle))
    QTest.mouseMove(viewport, position(window, *target))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=position(window, *target))
    assert tuple(window.project.lines) != original
    expected_width = group_bounds(original)[2]-group_bounds(original)[0]
    after = group_bounds(window.project.lines)
    assert after[2]-after[0] == pytest.approx(expected_width*1.3, abs=.18)
    window.undo()
    assert tuple(window.project.lines) == original
    window.redo()
    assert tuple(window.project.lines) != original


def test_click_drag_move_and_numerical_edit(desktop):
    window = desktop
    window.snap = True
    window.snap_pitch = .5
    window.actions["rectangle"].trigger()
    viewport = window.canvas.viewport()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=position(window, 2, 2))
    QTest.mouseMove(viewport, position(window, 5, 4))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=position(window, 5, 4))
    assert group_bounds(window.project.lines) == (2, 2, 5, 4)
    window.canvas.items[0].setSelected(True)
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=position(window, 3.5, 3))
    QTest.mouseMove(viewport, position(window, 4.5, 4))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=position(window, 4.5, 4))
    assert group_bounds(window.project.lines) == (3, 3, 6, 5)
    assert [field.text() for field in window.fields[:4]] == ["3", "3", "3", "2"]
    window.docks[3].show()
    for field, value in zip(window.fields, ("2", "2", "4", "3")):
        field.setFocus()
        QTest.keyClick(field, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClicks(field, value)
    QTest.mouseClick(window.apply_properties, Qt.MouseButton.LeftButton)
    assert group_bounds(window.project.lines) == (2, 2, 6, 5)


def test_nudge_modifiers_repeat_focus_and_locked_layer(desktop):
    from PySide6.QtGui import QKeyEvent

    window = desktop
    unlocked = Line(2, 2, 3, 2)
    locked = Line(4, 2, 5, 2, layer="Locked")
    other = Line(6, 2, 7, 2)
    window.change_project(replace(window.project, lines=[unlocked, locked, other],
                                  layers=[Layer(), Layer("Locked", locked=True)]))
    window.canvas.items[0].setSelected(True)
    window.canvas.items[2].setSelected(True)
    window.canvas.setFocus()
    QTest.keyClick(window.canvas, Qt.Key.Key_Right)
    QTest.keyClick(window.canvas, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(window.canvas, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(window.canvas, Qt.Key.Key_Down)
    repeated = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier, "", True)
    QApplication.sendEvent(window.canvas, repeated)
    assert window.project.lines[0].z1 == pytest.approx(2.009)
    assert window.project.lines[0].x1 == pytest.approx(2.08)
    assert window.project.lines[2].x1 == pytest.approx(2.08)
    assert window.project.lines[1] == locked
    window.undo()
    assert window.project.lines[0].x1 == pytest.approx(2.1)
    window.redo()
    assert window.project.lines[0].x1 == pytest.approx(2.08)
    window.canvas.items[0].setSelected(True)
    before = window.project
    window.docks[3].show()
    field = window.fields[0]
    field.setFocus()
    field.setCursorPosition(0)
    QTest.keyClick(field, Qt.Key.Key_Right)
    assert field.cursorPosition() == 1 and window.project == before


def turning_project(lines=None):
    lines = [Line(-2, .75, -1, .5), Line(-1, .5, 0, .5),
             Line(0, .5, 0, .7), Line(0, .7, 2, .7)] if lines is None else lines
    setup = Setup(z_min=-4, z_max=4, x_max=2, clearance=1.3)
    stock = Stock(2, 6, -3, .2, .2)
    tool = Tool(nose=.05, width=.18)
    project = Project(lines, Machine("radius", "x"), machining=Machining(setup, stock, (tool,)))
    indices = tuple(range(len(lines)))
    op = Operation("Rough", OPERATIONS[0], profile=indices, profile_stamp=profile_stamp(lines, indices),
                   depth=.11, tolerance=.0005, allowance=.04)
    return project, op


def cut(path):
    return [motion for motion in path.motions if motion.kind == "Cut"]


def test_cut_levels_allowance_compensation_and_clearance():
    project, rough = turning_project()
    finish = replace(rough, kind=OPERATIONS[1], name="Finish")
    finishing = generate(project, finish)
    roughing = generate(project, rough)
    heights = sorted({m.end[1] for m in cut(roughing)}, reverse=True)
    assert len(heights) >= 4
    assert all(a-b <= rough.depth+1e-9 for a, b in zip([1.05, *heights], heights))
    assert heights[-1] >= .5+.05+.04
    low = next(m for m in cut(finishing) if m.start[0] > -.9 and m.end[0] < -.1)
    assert low.end[1] == pytest.approx(.55, abs=finish.tolerance)
    assert all(m.start[0] >= m.end[0] for m in cut(finishing))
    assert all(a.end == b.start for a, b in zip(roughing.motions, roughing.motions[1:]))
    assert all(m.start[1] >= 1.1 and m.end[1] >= 1.1 for m in roughing.motions if m.kind == "Rapid")
    assert any(m.kind == "Approach" and m.feed == rough.plunge for m in roughing.motions)
    assert any(m.kind == "Retract" for m in finishing.motions)


def test_facing_and_verification_gates():
    project, operation = turning_project()
    face = replace(operation, kind="Facing", face_z=2.4, face_radius=.1)
    moves = cut(generate(project, face))
    assert len(moves) == 3
    assert moves[-1].end == pytest.approx((2.45, .1))
    assert all(m.start[0] == m.end[0] for m in moves)
    assert max(a.end[0]-b.end[0] for a, b in zip(moves, moves[1:])) <= face.depth
    for kind, error in (("Threading", "synchronization"), ("Grooving", "not implemented")):
        with pytest.raises(ValueError, match=error):
            generate(project, replace(operation, kind=kind))
    project.machining = replace(project.machining, setup=replace(project.machining.setup, z_max=1))
    with pytest.raises(ValueError, match="travel"):
        generate(project, operation)
    project.machining = replace(project.machining, setup=Setup())
    project.machining = replace(project.machining, stock=Stock(2, 6, -3, .99, .2))
    with pytest.raises(ValueError, match="workholding"):
        generate(project, operation)


def test_curves_mapping_persistence_and_stale_profile(tmp_path):
    lines = [Line(-2, .6, -1, .6), Bezier(-1, .6, -.5, .4, .5, .4, 1, .6),
             Curve(1, .8, .2, .2, start=-90, sweep=90)]
    project, operation = turning_project(lines)
    operation = replace(operation, kind=OPERATIONS[1], direction=DIRECTIONS[1], compensate=False)
    swapped = [replace(lines[0], z1=.6, x1=2, z2=.6, x2=1),
               Bezier(.6, 1, .4, .5, .4, -.5, .6, -1),
               Curve(.8, -1, .2, .2, rotation=-90, start=-90, sweep=90)]
    mapping = Machine("diameter", "y", -1, 1)
    assert mapping.machining_coordinates(.6, 2) == (-2, .6)
    project.machining = replace(project.machining, operations=(operation,))
    file = tmp_path/"turning.lathe.json"
    project.save(file)
    loaded = Project.load(file)
    assert loaded == project
    profile = ordered_profile(loaded, operation)
    assert profile[0] == (-2, .6)
    assert profile[-1] == pytest.approx((1.2, .8))
    assert min(r for _, r in profile) == pytest.approx(.45, abs=.0005)
    assert cut(generate(loaded, operation))[0].start == (-2, .6)
    loaded.lines[1] = swapped[1]
    with pytest.raises(ValueError, match="referenced drawing profile changed"):
        generate(loaded, operation)


def test_machining_workspace_gui_and_invalidation(desktop):
    window = desktop
    project, _ = turning_project()
    window.change_project(project)
    for item in window.canvas.items:
        item.setSelected(True)
    window.tabs.setCurrentIndex(1)
    panel = window.machining
    QTest.mouseClick(button(panel, "Add"), Qt.MouseButton.LeftButton)
    assert panel.row() == 0
    assert window.project.machining.operations[0].profile == tuple(range(4))
    QTest.mouseClick(button(panel, "Generate Toolpaths"), Qt.MouseButton.LeftButton)
    assert panel.paths and panel.view.paths
    panel.pass_filter.setCurrentIndex(1)
    assert panel.view.only_pass == 1
    panel.play()
    panel.step()
    assert panel.view.playhead == 1
    panel.reset_playback()
    assert panel.view.playhead is None
    QTest.mouseClick(button(panel, "Duplicate"), Qt.MouseButton.LeftButton)
    assert len(window.project.machining.operations) == 2 and not panel.paths
    QTest.mouseClick(button(panel, "Up"), Qt.MouseButton.LeftButton)
    assert window.project.machining.operations[0].name.endswith("copy")
    panel.inputs.widgets["name"].setText("Renamed")
    panel.inputs.widgets["enabled"].setChecked(False)
    QTest.mouseClick(button(panel, "Apply Operation Settings"), Qt.MouseButton.LeftButton)
    assert window.project.machining.operations[0].name == "Renamed"
    assert not window.project.machining.operations[0].enabled
    QTest.mouseClick(button(panel, "Delete"), Qt.MouseButton.LeftButton)
    assert len(window.project.machining.operations) == 1
    QTest.mouseClick(button(panel, "Generate Toolpaths"), Qt.MouseButton.LeftButton)
    assert panel.paths
    panel.tree.topLevelItem(0).setCheckState(0, Qt.CheckState.Unchecked)
    assert not panel.view.paths
    window.tabs.setCurrentIndex(0)
    window.change_lines([replace(project.lines[0], x2=.55), *project.lines[1:]])
    assert not panel.paths
    window.tabs.setCurrentIndex(3)
    assert "restricted" in window.stack.currentWidget().layout().itemAt(1).widget().text()


def test_stock_and_tool_dialogs(desktop):
    stock = StockDialog(desktop.project.machining.stock, desktop)
    stock.show()
    field = stock.inputs.widgets["diameter"]
    field.selectAll()
    QTest.keyClicks(field, "3.25")
    assert stock.view.stock.diameter == 3.25
    stock.submit()
    assert stock.result_stock.diameter == 3.25
    tools = ToolDialog(desktop.project.machining.tools, desktop)
    tools.show()
    QTest.mouseClick(button(tools, "Add Tool"), Qt.MouseButton.LeftButton)
    tools.inputs.widgets["orientation"].setCurrentIndex(1)
    tools.inputs.widgets["width"].setText(".2")
    QTest.mouseClick(button(tools, "Apply Tool Changes"), Qt.MouseButton.LeftButton)
    assert tools.view.tool.orientation == "Toward +Z"
    assert tools.tools[-1].width == .2
    tools.accept()


def test_wagon_spoke_reference_geometry_and_documented_differences():
    import json
    from pathlib import Path

    points = json.loads((Path(__file__).parent/"fixtures/wagon-spoke-profile.json").read_text())
    lines = [Line(*a, *b) for a, b in zip(points, points[1:])]
    project = Project(lines, Machine("radius", "x", 1, -1))
    ids = tuple(range(len(lines)))
    finish = Operation("Spoke finish", OPERATIONS[1], profile=ids, profile_stamp=profile_stamp(lines, ids))
    rough = replace(finish, name="Spoke rough", kind=OPERATIONS[0])
    finishing, roughing = generate(project, finish), generate(project, rough)
    assert len(finishing.profile) == 26
    assert finishing.profile[0] == pytest.approx((-10.9587118445, 1.1750281566))
    assert min(radius for _, radius in finishing.profile) == pytest.approx(.3131215549)
    assert any("reverse shoulders" in warning for warning in finishing.warnings)
    assert all(m.start[0] >= m.end[0] for m in cut(finishing))
    # The reference has uncompensated-looking X0.375 and X0.500 lands.
    # Offline motion here is expressed at the center of an assumed .015 in nose.
    by_land = [m for m in cut(finishing) if -8 < (m.start[0]+m.end[0])/2 < -2]
    assert any(abs(m.start[1]-.51503) < .0004 for m in by_land)
    assert max(m.pass_number for m in roughing.motions) > 1
    assert min(m.start[1] for m in cut(roughing)) >= .31312+.015+.025
    assert all(a.end == b.start for a, b in zip(finishing.motions, finishing.motions[1:]))
