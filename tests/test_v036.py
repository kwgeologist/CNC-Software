"""Selection rendering, font persistence and offline workspace navigation."""
from dataclasses import replace
import json
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from cnc_lathe.appearance import Appearance
from cnc_lathe.curves import Curve
from cnc_lathe.desktop import MainWindow
from cnc_lathe.lettering import Lettering, installed_font_families, lettering_path, outlined
from cnc_lathe.project import Line, Machine, Project
from test_v030 import desktop


def test_selection_colors_are_display_only_and_restore(desktop, monkeypatch):
    window = desktop
    shape = Line(0, 0, 3, 1, appearance=Appearance(color="#365b82"))
    curve = Curve(5, 2, 1, 1, appearance=Appearance(color="#8c5632"))
    text = Lettering(1, 4, "Lathe", .6, appearance=Appearance(color="#176a51"))
    window.change_lines([shape, curve, text])
    for item in window.canvas.items:
        item.setSelected(True)
    assert all(item.pen().color() == QColor("red") for item in window.canvas.items)
    assert window.canvas.items[-1].brush().color() == QColor("red")
    from PySide6.QtWidgets import QColorDialog

    monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor("#7148b4"))
    window.choose_selection_color()
    assert window.settings.value("selection_color") == "#7148b4"
    assert all(item.pen().color() == QColor("#7148b4") for item in window.canvas.items)
    window.canvas.scene().clearSelection()
    assert [item.pen().color().name() for item in window.canvas.items] == [
        "#365b82", "#8c5632", "#176a51"]
    assert window.project.lines == [shape, curve, text]


def test_text_font_preview_edit_outlines_and_project_roundtrip(desktop, tmp_path):
    window = desktop
    if sys.platform == "win32" and QApplication.platformName() == "offscreen":
        # Qt's Windows offscreen plugin supplies no system font families.
        environment = dict(os.environ, QT_QPA_PLATFORM="windows")
        subprocess.run([sys.executable, "-m", "pytest", "-q", __file__ +
                        "::test_text_font_preview_edit_outlines_and_project_roundtrip"],
                       env=environment, check=True, timeout=60)
        return
    families = installed_font_families()
    assert families and list(families) == sorted(set(families), key=str.casefold)
    family, style = next((family, style) for family in families for style in QFontDatabase.styles(family)
                         if "bold" in style.casefold())
    window.edit_vectors("text")
    editor = window.precision
    assert [editor.font_family.itemText(i) for i in range(editor.font_family.count())] == list(families)
    editor.fields[0].setText("Wagon")
    editor.fields[4].setText(family)
    editor.font_style.setCurrentIndex(editor.font_style.findData(style))
    assert editor.font_sample.text() == "Wagon" and editor.font_sample.font().bold()
    window.apply_vectors()
    original = window.project.lines[0]
    assert (original.family, original.style_name) == (family, style)
    assert outlined(original) and lettering_path(original) != lettering_path(replace(original, style_name=""))
    window.canvas.items[0].setSelected(True)
    window.inspect_vector_selection()
    editor = window.selection_editor
    assert editor.font_style.currentData() == style
    editor.fields[0].setText("Spokes")
    window.apply_vector_edit(editor, (0,))
    assert len(window.project.lines) == 1
    assert window.project.lines[0].text == "Spokes"
    path = tmp_path/"fonts.lathe.json"
    window.project.save(path)
    assert Project.load(path) == window.project


def test_unavailable_font_preserves_text_and_blocks_wrong_outlines(desktop):
    window = desktop
    text = Lettering(0, 0, "Spoke", .5, "Unavailable CAD Example", style_name="Bold Italic")
    window.change_lines([text])
    window.canvas.items[0].setSelected(True)
    window.inspect_vector_selection()
    assert "fallback" in window.selection_editor.font_sample.toolTip()
    assert window.selection_editor.font_style.currentData() == text.style_name
    assert not lettering_path(text).isEmpty()
    window.vectorize_text()
    assert window.project.lines == [text]
    assert "installed font" in window.statusBar().currentMessage()


def test_empty_startup_workspace_activation_and_return(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = QSettings(str(tmp_path/"workspaces.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.show()
    app.processEvents()
    assert window.stack.currentWidget() is window.opening
    assert not window.active and not window.project.lines
    window.actions["show_machine"].trigger()
    assert window.stack.currentWidget() is window.machining
    assert window.machining.tree.isVisible()
    window.actions["show_simulation"].trigger()
    assert window.stack.currentWidget() is window.simulation
    assert window.simulation.slider.isVisible()
    assert "Generate toolpaths" in window.simulation.status.text()
    window.tabs.setCurrentIndex(0)
    assert window.stack.currentWidget() is window.opening
    window.close()


def test_spoke_navigation_and_simulation(desktop):
    points = json.loads((Path(__file__).parent/"fixtures/wagon-spoke-profile.json").read_text())
    lines = [Line(*a, *b) for a, b in zip(points, points[1:])]
    window = desktop
    window.change_project(Project(lines, Machine("radius", "x", 1, -1)))
    for item in window.canvas.items:
        item.setSelected(True)
    window.actions["show_machine"].trigger()
    assert window.stack.currentWidget() is window.machining
    window.machining.kind.setCurrentText("External finishing")
    window.machining.add()
    window.machining.calculate()
    assert window.machining.paths
    window.actions["show_simulation"].trigger()
    assert window.stack.currentWidget() is window.simulation
    window.simulation.slider.setValue(len(window.simulation.frames))
    assert window.simulation.state.remaining.area < window.simulation.state.original.area
