"""Capture v0.3.6 startup, lettering and supplied spoke workflows."""
import argparse
from pathlib import Path

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.job import Job
from cnc_lathe.lettering import installed_font_families, lettering_path
from cnc_lathe.project import Machine, Project


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dxf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    settings = QSettings(str(args.output/"capture.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.resize(1500, 900)
    window.show()

    def capture(name):
        app.processEvents()
        if not window.grab().save(str(args.output/(name+".png"))):
            raise OSError(name)

    window.actions["show_machine"].trigger()
    assert window.stack.currentWidget() is window.machining
    capture("01-machining-before-drawing")
    window.actions["show_simulation"].trigger()
    assert window.stack.currentWidget() is window.simulation
    capture("02-simulation-before-drawing")

    window.project = Project(job=Job(width=13, height=8))
    window.activate()
    app.processEvents()
    window.canvas.centerOn(5, -3)
    window.edit_vectors("rectangle_size")
    for field, value in zip(window.precision.fields, ("1", "1.25", "4", "2.25", "0")):
        field.setText(value)
    window.apply_vectors()
    point = window.canvas.mapFromScene(QPointF(3, -1.25))
    QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=point)
    assert len(window.selection) == 4
    capture("03-direct-red-vector-selection")
    window.edit_vectors("text")
    editor = window.precision
    family, style = next((family, style) for family in installed_font_families()
                         for style in QFontDatabase.styles(family) if style == "Bold")
    for field, value in zip(editor.fields, ("Wagon wheel spokes", "1", "5", ".52", family, "0")):
        field.setText(value)
    editor.font_style.setCurrentIndex(editor.font_style.findData(style))
    capture("04-font-family-style-and-preview")
    window.apply_vectors()
    entity = window.project.lines[-1]
    element = lettering_path(entity).elementAt(1)
    position = window.canvas.mapFromScene(QPointF(element.x, element.y))
    QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=position)
    assert window.selection_editor and window.selection_editor.tool == "text"
    capture("05-existing-text-selected-for-edit")

    lines, layers = read_drawing(args.dxf, assume_inches=True, flip_y=False)
    window.change_project(Project(lines, Machine("radius", "x", 1, -1),
                                  layers=layers, active_layer=layers[0].name))
    window.canvas.fit_drawing()
    for item in window.canvas.items:
        item.setSelected(True)
    capture("06-spoke-drawing-profile-selection")
    window.actions["show_machine"].trigger()
    window.machining.kind.setCurrentText("External roughing")
    window.machining.add()
    window.machining.kind.setCurrentText("External finishing")
    window.machining.add()
    window.machining.calculate()
    assert len(window.machining.paths) == 2, window.machining.notice.text()
    capture("07-spoke-machining-generated-paths")
    window.actions["show_simulation"].trigger()
    window.simulation.slider.setValue(len(window.simulation.frames)//2)
    capture("08-spoke-simulation-stock-removal")
    window.dirty = False
    window.close()


if __name__ == "__main__":
    main()
