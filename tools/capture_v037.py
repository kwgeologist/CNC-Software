"""Capture both real Drawing → Machining → Simulation workflows."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QContextMenuEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.project import Machine, Project


def run(dxf, output, settings):
    app = QApplication([])
    window = MainWindow(settings)
    window.resize(1500, 900)
    window.show()
    window.project = Project(machine=Machine("radius", "x"))
    window.activate()
    app.processEvents()

    def capture(name, menu=None):
        app.processEvents()
        pixmap = window.grab()
        if menu is not None:
            painter = QPainter(pixmap)
            painter.drawPixmap(window.mapFromGlobal(menu.mapToGlobal(menu.rect().topLeft())), menu.grab())
            painter.end()
        assert pixmap.save(str(output/f"{name}.png"))

    def canvas_point(x, y):
        return window.canvas.mapFromScene(QPointF(x, -y))

    for points in (((2, .8), (7, .5)), ((2, 1.25), (7, 1.25))):
        window.edit_vectors("line")
        for xy in points:
            QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=canvas_point(*xy))
        window.navigation(False)
    assert window.project.lines and window.path is None
    window.navigation(False)
    cursor = canvas_point(4.5, .65)
    viewport = window.canvas.viewport()
    QApplication.sendEvent(viewport, QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse, cursor, viewport.mapToGlobal(cursor)))
    assert window.selection == [0]
    menu = next(menu for menu in window.findChildren(QMenu) if menu.isVisible())
    capture("01-new-drawing-context-menu", menu)
    menu.close()

    def workflow(prefix, operation_types):
        window.open_workspace(1)
        panel = window.machining
        assert panel.view.drawing_paths and any(selected for _, selected in panel.view.drawing_paths)
        capture(f"{prefix}-machining-before-generation")
        for operation in operation_types:
            panel.kind.setCurrentText(operation)
            panel.add()
        panel.calculate()
        assert len(panel.paths) == len(operation_types), panel.notice.text()
        capture(f"{prefix}-machining-generated")
        window.open_workspace(2)
        assert window.simulation.frames
        window.simulation.slider.setValue(len(window.simulation.frames)//2)
        capture(f"{prefix}-simulation")

    workflow("02-new-drawing", ["External finishing"])
    window.open_workspace(0)
    lines, layers = read_drawing(dxf, assume_inches=True, flip_y=False)
    window.change_project(Project(lines, Machine("radius", "x", 1, -1), layers=layers, active_layer=layers[0].name))
    window.canvas.fit_drawing()
    window.select_all_vectors()
    capture("03-supplied-spoke-dxf")
    workflow("04-supplied-spoke", ["External roughing", "External finishing"])
    window.dirty = False
    window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dxf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        run(args.dxf, args.output, QSettings(str(Path(temporary)/"capture.ini"), QSettings.Format.IniFormat))


if __name__ == "__main__":
    main()
