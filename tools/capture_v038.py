"""Capture the new drawing and supplied DXF workflows from the Qt application."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QFileDialog

from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.geometry import group_bounds


def capture_workflows(dxf, output, temporary):
    app = QApplication([])
    window = MainWindow(QSettings(str(temporary/"settings.ini"), QSettings.Format.IniFormat))
    window.resize(1500, 950)
    window.show()

    def capture(stem):
        app.processEvents()
        assert window.grab().save(str(output/f"{stem}.png"))

    capture("01-startup")
    window.actions["new"].trigger()
    setup = window.setup_page
    setup.width.setValue(20)
    setup.height.setValue(6)
    setup.thickness.setValue(2.5)
    setup.material.setCurrentText("Hardwood")
    capture("02-single-sided-job-setup")
    setup.commit()
    app.processEvents()
    window.canvas.zoom(.8)
    window.actions["snap"].trigger()
    window.snap_pitch = .125
    window.edit_vectors("polyline")
    points = [(-11, 1.125), (-11, .375), (-7, .375), (-7, .625),
              (-4, .625), (1, .875), (4, .625), (7, .375), (11, .375), (11, 1)]
    for x, y in points:
        location = window.canvas.mapFromScene(QPointF(x, -y))
        assert window.canvas.viewport().rect().contains(location)
        QTest.mouseClick(window.canvas.viewport(), Qt.MouseButton.LeftButton, pos=location)
    QTest.keyClick(window.canvas, Qt.Key.Key_Return)
    assert group_bounds(window.project.lines) == (-11, .375, 11, 1.125)
    window.canvas.fit_drawing()
    capture("03-representative-spoke-drawn-beyond-page")
    native = temporary/"Representative spoke.lathe.json"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(native), "")):
        assert window.save()
    assert window.load_path(native)
    window.select_all_vectors()
    capture("04-reopened-spoke-selected")

    window2 = MainWindow(QSettings(str(temporary/"import.ini"), QSettings.Format.IniFormat))
    window.close()
    window = window2
    window.resize(1500, 950)
    window.show()

    def import_options(dialog):
        for box in dialog.findChildren(QCheckBox):
            box.setChecked(True)
        return QDialog.DialogCode.Accepted

    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(dxf), "")), patch.object(QDialog, "exec", import_options):
        window.actions["import"].trigger()
    setup = window.setup_page
    setup.width.setValue(20)
    setup.height.setValue(6)
    setup.commit()
    window.canvas.fit_drawing()
    before = group_bounds(window.project.lines)
    assert len(window.project.lines) == 25 and before[0] < -10 and before[2] > 10
    capture("05-supplied-spoke-dxf")
    path = temporary/"Supplied round trip.dxf"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
        window.actions["export"].trigger()
    after, _ = read_drawing(path, assume_inches=False, flip_y=False)
    assert len(after) == 25 and all(abs(a-b) < 1e-9 for a,b in zip(before, group_bounds(after)))
    window.select_all_vectors()
    window.open_workspace(1)
    assert len(window.machining.view.drawing_paths) == 25
    assert not window.project.machining.operations and not window.machining.paths
    capture("06-complete-dxf-profile-in-machining")
    window.dirty = False
    window.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dxf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        capture_workflows(args.dxf, args.output, Path(temp))


if __name__ == "__main__":
    main()
