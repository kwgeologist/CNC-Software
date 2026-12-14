"""Drawing setup, off-page geometry and mixed profile editing regressions."""
from dataclasses import replace

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QToolButton

from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.dxf import read_drawing
from cnc_lathe.geometry import group_bounds
from cnc_lathe.job import DATUMS, JOB_TYPES, Job
from cnc_lathe.project import Line, Machine, Project
from test_v030 import desktop, position


def test_job_setup_units_metadata_preview_cancel_and_reopen(desktop, tmp_path):
    window = desktop
    old = Job(width=10, height=5, datum="lower-left")
    edge = Line(-2, 1, 12, 2, name="Off-page profile")
    window.change_project(Project([edge], Machine("radius", "x"), old))
    window.edit_job()
    form = window.setup_page
    for key, (ax, ay) in DATUMS.items():
        next(button for button in form.datum.buttons() if button.property("datum") == key).click()
        assert form.model().sheet == (-10*ax, -5*ay)
    for kind in JOB_TYPES:
        form.job_type.setCurrentText(kind)
        assert form.model().job_type == kind
    form.units.setCurrentIndex(form.units.findData("mm"))
    assert (form.width.value(), form.height.value(), form.thickness.value()) == (254, 127, 3.175)
    form.grid.setChecked(False)
    form.z_zero.setCurrentText("Machine Bed")
    form.thickness.setValue(19.05)
    form.offset.setChecked(True)
    form.x.setValue(25.4)
    form.y.setValue(-12.7)
    form.material.setCurrentText("Hardwood")
    form.width.setValue(508)
    form.height.setValue(254)
    form.scale_design.setChecked(True)
    assert form.canvas.geometry == [Line(-5, 2.5, 23, 4.5, name=edge.name)]
    form.cancelled.emit()
    assert window.project.job == old and window.project.lines == [edge]

    window.edit_job()
    form = window.setup_page
    form.job_type.setCurrentText("Double Sided")
    form.z_zero.setCurrentText("Machine Bed")
    form.thickness.setValue(.75)
    form.width.setValue(30)
    form.height.setValue(10)
    form.scale_design.setChecked(True)
    form.material.setCurrentText("Hardwood")
    form.default.setChecked(True)
    form.commit()
    committed = window.project
    assert committed.lines == [Line(-4, 2, 24, 4, name=edge.name)]
    assert committed.machine == Machine("radius", "x")
    assert committed.job.thickness == .75 and committed.job.material == "Hardwood"
    assert committed.job.paper == "#f1e0c6" and window.default_job() == committed.job
    window.undo()
    assert window.project.lines == [edge] and window.project.job == old
    window.redo()
    assert window.project == committed
    path = tmp_path/"job.lathe.json"
    committed.save(path)
    assert window.load_path(path) and window.project == committed


def test_off_page_mouse_edit_fit_dxf_and_machining(desktop, tmp_path, monkeypatch):
    window = desktop
    window.change_project(Project(machine=Machine("radius", "x"),
                                  job=Job(width=6, height=4, datum="lower-left")))
    window.canvas.fit_drawing()
    window.canvas.zoom(.6)
    window.edit_vectors("line")
    assert not window.project.lines
    window.snap = True
    window.snap_pitch = .25
    for x, y in ((-1, .75), (7, .5)):
        cursor = position(window, x, y)
        assert window.canvas.viewport().rect().contains(cursor)
        QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=cursor)
    window.navigation(False)
    assert window.project.lines == [Line(-1, .75, 7, .5)]
    window.canvas.fit_drawing()
    cursor = position(window, 6.6, .5125)
    QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=cursor)
    assert window.selection == [0]
    window.object_snap = True
    assert window.constrain_point(7.015, .51) == (7, .5)
    QTest.keyClick(window.canvas, Qt.Key.Key_Right)
    assert window.project.lines[0].z2 == pytest.approx(7.01)
    window.undo()
    assert window.project.lines == [Line(-1, .75, 7, .5)]
    window.canvas.items[0].setSelected(True)
    path = tmp_path/"off-page.lathe.json"
    window.project.save(path)
    assert Project.load(path).lines == window.project.lines
    dxf = tmp_path/"off-page.dxf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(dxf), ""))
    window.actions["export"].trigger()
    lines, _ = read_drawing(dxf, assume_inches=False, flip_y=False)
    assert lines == [Line(-1, .75, 7, .5)]
    window.open_workspace(1)
    path, selected = window.machining.view.drawing_paths[0]
    assert selected and path.elementAt(0).x == -1 and path.elementAt(1).x == 7
    assert not window.project.machining.operations


def test_pan_expands_beyond_preexisting_scene_limits(desktop):
    canvas = desktop.canvas
    old_bounds = canvas.sceneRect()
    desktop.navigation(True)
    canvas.centerOn(old_bounds.right(), 0)
    canvas.extend_pan_area()
    assert canvas.sceneRect().right() > old_bounds.right()
    assert canvas.drawing_bounds().right() == desktop.project.job.width/2


@pytest.mark.parametrize("command", ["join_straight", "join_curve"])
def test_mixed_profile_connector_preserves_params_and_undo(desktop, command):
    window = desktop
    arc = Curve(0, 0, 1, 1, start=0, sweep=90, name="Shoulder")
    edge = Bezier(0, 2, 0, 3, 0, 4, 0, 5, name="Spoke")
    window.change_lines([arc, edge])
    window.select_all_vectors()
    button = window.tools.findChild(QToolButton, command)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    first, bridge, last = window.project.lines
    assert first == arc and last == edge
    assert (bridge.z1, bridge.x1) == pytest.approx(arc.point(90))
    assert (bridge.z2, bridge.x2) == (0, 2)
    if command == "join_curve":
        assert isinstance(bridge, Bezier) and bridge.c2x == 0
    window.undo()
    assert window.project.lines == [arc, edge]
    window.redo()
    assert group_bounds(window.project.lines)[3] == 5


def test_save_as_preserves_original_and_orders_recent_projects(desktop, tmp_path, monkeypatch):
    window = desktop
    first = tmp_path/"spoke.lathe.json"
    second = tmp_path/"spoke-revision.lathe.json"
    original = Line(-2, .9, 4, .6)
    revised = replace(original, z2=6)
    window.change_lines([original])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(first), ""))
    window.actions["save"].trigger()
    window.change_lines([revised])
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(second), ""))
    window.actions["save_as"].trigger()
    assert window.recents[:2] == [str(second), str(first)]
    assert Project.load(first).lines == [original] and Project.load(second).lines == [revised]
    window.open_recent(str(first))
    assert window.project.lines == [original] and window.recents[0] == str(first)
