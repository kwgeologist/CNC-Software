"""Capture live Drawing workflows with application input events."""
import argparse
from pathlib import Path

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from cnc_lathe.desktop import MainWindow
from cnc_lathe.job import Job
from cnc_lathe.project import Project


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    settings = QSettings(str(args.output/"capture.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.resize(1380, 850)
    window.project = Project(job=Job(width=12, height=8))
    window.show()
    window.activate()
    app.processEvents()
    window.canvas.centerOn(4, -3)
    window.snap = True
    window.snap_pitch = .25

    def save(name):
        app.processEvents()
        if not window.grab().save(str(args.output/(name+".png"))):
            raise OSError(name)

    def point(x, y):
        return window.canvas.mapFromScene(QPointF(x, -y))

    def apply(editor):
        button = next(child for child in editor.findChildren(QPushButton) if child.text() == "Apply")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    view = window.canvas.viewport()
    click = Qt.MouseButton.LeftButton
    window.edit_vectors("rectangle")
    save("01-rectangle-open-empty-canvas")
    QTest.mousePress(view, click, pos=point(1, 1))
    QTest.mouseMove(view, point(5.5, 3.5))
    save("02-drawing-live-dimensions")
    QTest.mouseRelease(view, click, pos=point(5.5, 3.5))
    assert len(window.project.lines) == 4
    QTest.mouseClick(view, click, pos=point(3, 1))
    assert window.selection_editor and window.selection_editor.tool == "rectangle_size"
    save("03-single-click-rectangle-parameters")
    for field, text in zip(window.selection_editor.fields, ("1.25", "1", "6", "3.25", "0")):
        field.setText(text)
    apply(window.selection_editor)
    assert len(window.project.lines) == 4
    save("04-rectangle-edited-in-place")
    window.edit_vectors("circle")
    for field, text in zip(window.precision.fields, ("9", "3", "1.25")):
        field.setText(text)
    apply(window.precision)
    QTest.mouseClick(view, click, pos=point(10.25, 3))
    assert window.selection_editor and window.selection_editor.tool == "circle"
    save("05-circle-parameters")
    window.dirty = False
    window.close()


if __name__ == "__main__":
    main()
