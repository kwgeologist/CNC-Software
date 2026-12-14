"""Drawing workflow regression tests with real pointer and Qt keyboard events."""
from math import isclose

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from cnc_lathe.curves import Curve
from cnc_lathe.geometry import group_bounds
from cnc_lathe.project import Line, Project
from cnc_lathe.vector_parameters import vector_parameters
from test_v030 import desktop


LEFT = Qt.MouseButton.LeftButton


def point(window, x, y):
    return window.canvas.mapFromScene(QPointF(x, -y))


def click(window, x, y, offset=QPoint()):
    QTest.mouseClick(window.canvas.viewport(), LEFT, pos=point(window, x, y)+offset)


def button(editor, text):
    return next(item for item in editor.findChildren(QPushButton) if item.text() == text)


def set_fields(editor, values):
    for field, value in zip(editor.fields, values):
        field.setText(str(value))


def test_creation_has_no_default_geometry_or_ghost_and_escape_cancels(desktop):
    window = desktop
    for command in ("rectangle", "line", "circle", "ellipse", "arc", "spline"):
        window.edit_vectors(command)
        assert not window.project.lines and not window.canvas.preview
        click(window, 1, 1)
        QTest.keyClick(window.canvas, Qt.Key.Key_Escape)
        assert window.precision is None
        assert not window.project.lines and not window.canvas.preview
    window.edit_vectors("rectangle_size")
    set_fields(window.precision, (1, 1, 5, 3, 0))
    assert not window.project.lines
    QTest.mouseClick(button(window.precision, "Cancel"), LEFT)
    assert not window.project.lines
    window.edit_vectors("rectangle_size")
    set_fields(window.precision, (1, 1, 5, 3, 0))
    QTest.mouseClick(button(window.precision, "Apply"), LEFT)
    assert len(window.project.lines) == 4


@pytest.mark.parametrize("zoom", [.65, 1.7, 3.1])
def test_single_boundary_click_opens_precise_rectangle_editor(desktop, zoom, tmp_path):
    window = desktop
    window.edit_vectors("rectangle_size")
    set_fields(window.precision, (-1, -1, 2, 2, 0))
    window.apply_vectors()
    window.canvas.zoom(zoom)
    window.canvas.centerOn(0, 0)
    click(window, 0, -1, QPoint(0, 5))
    assert window.selection == [0, 1, 2, 3]
    editor = window.selection_editor
    assert editor.tool == "rectangle_size"
    assert tuple(float(field.text()) for field in editor.fields[:4]) == pytest.approx((-1, -1, 2, 2))
    group = window.project.lines[0].group
    set_fields(editor, (-.5, -.25, 2.5, 1.5, 0))
    QTest.mouseClick(button(editor, "Apply"), LEFT)
    assert len(window.project.lines) == 4
    assert all(item.group == group for item in window.project.lines)
    assert group_bounds(window.project.lines) == pytest.approx((-.5, -.25, 2, 1.25))
    window.undo()
    assert float(window.selection_editor.fields[2].text()) == 2
    window.redo()
    assert float(window.selection_editor.fields[2].text()) == 2.5
    path = tmp_path/"rectangle.lathe.json"
    window.project.save(path)
    assert Project.load(path).lines == window.project.lines


def test_circle_and_ellipse_edit_in_place(desktop):
    window = desktop
    window.change_lines([Curve(2, 2, 1, 1), Curve(6, 3, 2, 1)])
    click(window, 3, 2)
    assert window.selection_editor.tool == "circle"
    set_fields(window.selection_editor, (2, 2, 1.25))
    QTest.mouseClick(button(window.selection_editor, "Apply"), LEFT)
    assert window.project.lines[0].major == 1.25
    click(window, 8, 3)
    assert window.selection_editor.tool == "ellipse"
    set_fields(window.selection_editor, (6, 3, 1.75, .75, 30))
    QTest.mouseClick(button(window.selection_editor, "Apply"), LEFT)
    assert len(window.project.lines) == 2
    assert window.project.lines[1].minor == .75


def test_rounded_rectangle_geometry_recovers_without_document_metadata(desktop):
    window = desktop
    window.edit_vectors("rectangle_size")
    set_fields(window.precision, (1, 2, 6, 3, 25))
    window.precision.rectangle_corner.setCurrentText("Round")
    window.precision.rectangle_size.setText(".3")
    window.apply_vectors()
    key, data, corner = vector_parameters(window.project.lines, 1)
    assert key == "rectangle_size"
    assert data == pytest.approx((1, 2, 6, 3, 25))
    assert corner[0] == "Round" and isclose(corner[1], .3)


def test_multiple_boundary_clicks_and_window_selection(desktop):
    window = desktop
    viewport = window.canvas.viewport()
    window.change_lines([Line(0, 1, 2, 1), Line(0, 3, 2, 3)])
    click(window, 1, 1)
    assert window.selection == [0]
    QTest.mouseClick(viewport, LEFT, Qt.KeyboardModifier.ShiftModifier, point(window, 1, 3))
    assert window.selection == [0, 1]
    QTest.mouseClick(viewport, LEFT, Qt.KeyboardModifier.ControlModifier, point(window, 1, 1))
    assert window.selection == [1]
    click(window, 4, 5)
    assert not window.selection
    start, finish = point(window, -1, 4), point(window, 3, 0)
    QTest.mousePress(viewport, LEFT, pos=start)
    QTest.mouseMove(viewport, finish)
    QTest.mouseRelease(viewport, LEFT, pos=finish)
    assert window.selection == [0, 1]
    assert len(window.project.lines) == 2


def test_mouse_resize_synchronizes_rectangle_and_keyboard_nudge(desktop):
    window = desktop
    viewport = window.canvas.viewport()
    window.edit_vectors("rectangle_size")
    set_fields(window.precision, (0, 0, 3, 2, 0))
    window.apply_vectors()
    click(window, 1.5, 0)
    assert window.selection_editor.tool == "rectangle_size"
    start, finish = point(window, 3, 2), point(window, 4.5, 3)
    QTest.mousePress(viewport, LEFT, pos=start)
    QTest.mouseMove(viewport, finish)
    QTest.mouseRelease(viewport, LEFT, pos=finish)
    assert float(window.selection_editor.fields[2].text()) == pytest.approx(4.5, abs=.1)
    before = float(window.selection_editor.fields[0].text())
    QTest.keyClick(window.canvas, Qt.Key.Key_Right)
    assert float(window.selection_editor.fields[0].text()) == pytest.approx(before+window.nudge_inches, abs=1e-9)
    assert len(window.project.lines) == 4
