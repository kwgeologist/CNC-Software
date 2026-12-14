"""Functional checks for the opening, setup, drawing and persistence workflow."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from cnc_lathe.desktop import MainWindow
from cnc_lathe.job import Job
from cnc_lathe.project import Line, Machine, Project
from cnc_lathe.sheet import ruler_step


def test_schema1_migration_and_mapping(tmp_path):
    path = tmp_path / "old.lathe.json"
    path.write_text(json.dumps({"schema_version": 1, "units": "in", "lines": [],
                                "machine": {"x_mode": "radius"}}), encoding="utf-8")
    assert Project.load(path) == Project(machine=Machine("radius"))
    assert Machine(axial_axis="y", axial_sign=-1).machining_coordinates(4, 7) == (-7, 4)


def test_datum_and_ruler_steps():
    job = Job(width=24, height=8, datum="upper-right", offset_x=2, offset_y=-1, use_offset=True)
    assert job.sheet == (-26, -7)
    assert ruler_step(40) == 2
    assert ruler_step(10) == 10


def test_open_setup_draw_save_and_reopen(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.show()
    app.processEvents()
    assert window.stack.currentWidget() == window.opening
    assert window.toolbar.isHidden()
    window.new_project()
    assert window.setup_page is not None
    window.setup_page.cancelled.emit()
    assert not window.active
    window.new_project()
    setup = window.setup_page
    setup.units.setCurrentIndex(setup.units.findData("mm"))
    assert setup.width.value() == 609.6
    setup.datum.buttons()[0].click()
    setup.offset.setChecked(True)
    setup.x.setValue(25.4)
    assert abs(setup.canvas.job.sheet[0] + 1) < 1e-9
    setup.commit()
    app.processEvents()
    assert window.active and window.project.job.units == "mm"
    window.edit_vectors("line")
    for field, text in zip(window.precision.fields, ("0", "0", "25.4", "50.8")):
        field.setText(text)
    assert len(window.canvas.preview) == 1
    window.apply_vectors()
    assert window.project.lines == [Line(0, 0, 1, 2)]
    window.canvas.items[0].setSelected(True)
    assert window.selection == [0]
    window.delete_lines()
    window.undo()
    assert window.project.lines == [Line(0, 0, 1, 2)]
    window.path = tmp_path / "sample.lathe.json"
    assert window.save()
    assert window.recents == [str(window.path.resolve())]
    window.close()
    reopened = MainWindow(settings)
    assert reopened.load_path(window.path)
    assert reopened.project == window.project
    assert reopened.active
    reopened.close()
