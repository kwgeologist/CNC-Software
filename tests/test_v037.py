"""Drawing context commands and the live manual turning preview."""
from dataclasses import replace

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu

from cnc_lathe.appearance import Appearance
from cnc_lathe.curves import Bezier
from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing, write_lines
from cnc_lathe.project import Layer, Line, Machine, Project
from test_v030 import desktop, position


def open_context(window, x, y):
    viewport = window.canvas.viewport()
    location = position(window, x, y)
    QApplication.sendEvent(viewport, QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse, location, viewport.mapToGlobal(location)))
    return next(menu for menu in window.findChildren(QMenu) if menu.isVisible())


def test_context_selection_and_clipboard_across_drawings(desktop, tmp_path, monkeypatch):
    source = desktop
    QApplication.clipboard().clear()
    source.change_project(Project([Line(1, 1, 4, 1, appearance=Appearance("#398c4a"), name="Outer edge"),
                                   Line(4, 1, 5, 2), Line(6, 2, 7, 3, layer="Locked")],
                                  layers=[Layer(), Layer("Locked", locked=True)]))
    source.canvas.fit_drawing()
    menu = open_context(source, 2, 1)
    assert source.selection == [0]
    assert not source.actions["paste"].isEnabled()
    assert any(action.text() == "Move to Layer" for action in menu.actions())
    menu.close()
    source.actions["select_all"].trigger()
    assert source.selection == [0, 1]
    menu = open_context(source, 2, 1)
    assert source.selection == [0, 1] and not source.actions["rename"].isEnabled()
    menu.close()
    source.actions["group"].trigger()
    menu = open_context(source, 2, 1)
    assert source.selection == [0, 1] and source.actions["ungroup"].isEnabled()
    source.actions["copy"].trigger()
    menu.close()

    target = MainWindow(QSettings(str(tmp_path/"other.ini"), QSettings.Format.IniFormat))
    target.show()
    target.activate()
    assert target.actions["paste"].isEnabled()
    target.actions["paste"].trigger()
    assert target.selection == [0, 1]
    original = source.project.lines[:2]
    pasted = target.project.lines
    assert pasted[0].group == pasted[1].group and pasted[0].group != original[0].group
    assert [replace(item, group=None) for item in pasted] == [replace(item, group=None) for item in original]
    target.undo()
    assert not target.project.lines
    target.redo()
    target.canvas.items[0].setSelected(True)
    target.actions["ungroup"].trigger()
    target.canvas.items[0].setSelected(True)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **kw: ("New name", True))
    target.actions["rename"].trigger()
    assert target.vector_name.text() == "New name"
    target.activateWindow()
    QApplication.processEvents()
    target.canvas.setFocus()
    QTest.keyClick(target.canvas, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    assert len(target.project.lines) == 3
    assert target.project.lines[-1].name == "New name"
    path = tmp_path/"renamed.lathe.json"
    target.project.save(path)
    assert Project.load(path) == target.project
    target.change_lines([Bezier(0, 0, 1, 1, 2, 1, 3, 0, name="Named spline")])
    target.canvas.items[0].setSelected(True)
    target.actions["duplicate"].trigger()
    assert target.project.lines[-1].name == "Named spline"
    target.dirty = False
    target.close()
    QApplication.clipboard().clear()


def test_live_drawing_fit_paths_and_stale_profile(desktop):
    window = desktop
    window.change_project(replace(window.project, machine=Machine("radius", "x")))
    window.change_lines([Line(2, .7, 5, .45), Line(-32, -2, -28, -2)])
    window.canvas.items[0].setSelected(True)
    window.machining.view.zoom_factor = 4
    window.open_workspace(1)
    QApplication.processEvents()
    panel = window.machining
    view = panel.view
    view.grab()
    assert panel.drawing_selection == (0,)
    assert [selected for _, selected in view.drawing_paths] == [True, False]
    assert view.zoom_factor == 1
    origin, sx, sy, center_z, center_x = view.camera
    for z, x in ((-32, -2), (5, .45)):
        assert view.rect().contains((origin + QPointF((z-center_z)*sx, (center_x-x)*sy)).toPoint())
    panel.kind.setCurrentText("External finishing")
    panel.add()
    panel.calculate()
    assert panel.paths and window.simulation.frames
    window.open_workspace(2)
    window.simulation.slider.setValue(len(window.simulation.frames))
    assert window.simulation.state.remaining.area < window.simulation.state.original.area
    window.open_workspace(0)
    window.change_lines([replace(window.project.lines[0], name="Finish"), window.project.lines[1]])
    assert panel.paths
    window.change_lines([replace(window.project.lines[0], x2=.5), window.project.lines[1]])
    window.open_workspace(1)
    assert panel.tree.topLevelItem(0).text(1) == "Regenerate"
    assert not panel.paths and not window.simulation.frames
    assert panel.view.drawing_paths[0][0].elementAt(1).y == .5
    window.open_workspace(0)
    window.canvas.items[0].setSelected(True)
    window.open_workspace(1)
    panel.tree.setCurrentItem(panel.tree.topLevelItem(0))
    panel.capture_profile()
    panel.calculate()
    assert panel.paths and window.simulation.frames


def test_dxf_handoff_without_saving(desktop, tmp_path):
    path = tmp_path/"drawing.dxf"
    write_lines(path, [Line(2, .65, 6, .5), Line(6, .5, 8, .5)])
    lines, layers = read_drawing(path, assume_inches=False, flip_y=False)
    window = desktop
    window.change_project(Project(lines, Machine("radius", "x"), layers=layers))
    window.actions["select_all"].trigger()
    window.open_workspace(1)
    assert window.path is None
    assert len(window.machining.view.drawing_paths) == 2
    window.machining.kind.setCurrentText("External finishing")
    window.machining.add()
    window.machining.calculate()
    assert window.machining.paths
    window.open_workspace(2)
    assert window.simulation.frames
