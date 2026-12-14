"""Capture application windows using the supplied wagon wheel DXF."""
import argparse
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.machining import Machining, Operation, profile_stamp
from cnc_lathe.machining_panel import StockDialog, ToolDialog
from cnc_lathe.project import Machine, Project


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("drawing", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    settings = QSettings(str(options.output/"capture.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.resize(1500, 880)
    lines, layers = read_drawing(options.drawing, assume_inches=True, flip_y=False)
    indices = tuple(range(len(lines)))
    stamp = profile_stamp(lines, indices)
    rough = Operation("Spoke roughing", "External roughing", profile=indices, profile_stamp=stamp, rough_cleanup=True)
    finish = replace(rough, name="Spoke finishing", kind="External finishing", trace_recesses=True)
    window.project = Project(lines, Machine("radius", "x", 1, -1), layers=layers,
                             active_layer=layers[0].name, machining=Machining(operations=(rough, finish)))
    window.activate()
    window.show()
    window.tabs.setCurrentIndex(1)
    panel = window.machining
    panel.tree.setCurrentItem(panel.tree.topLevelItem(0))
    panel.calculate()
    if len(panel.paths) != 2:
        raise ValueError(panel.notice.text())

    def save(widget, name):
        widget.show()
        app.processEvents()
        if not widget.grab().save(str(options.output/(name+".png"))):
            raise OSError(f"Could not save screenshot {name}.")

    save(window, "01-machining")
    stock = StockDialog(window.project.machining.stock, window)
    save(stock, "02-stock-setup")
    stock.close()
    tool = ToolDialog(window.project.machining.tools, window)
    save(tool, "03-tool-library")
    tool.close()
    panel.tree.topLevelItem(1).setCheckState(0, Qt.CheckState.Unchecked)
    save(window, "04-roughing")
    panel.tree.topLevelItem(0).setCheckState(0, Qt.CheckState.Unchecked)
    panel.tree.topLevelItem(1).setCheckState(0, Qt.CheckState.Checked)
    panel.tree.setCurrentItem(panel.tree.topLevelItem(1))
    save(window, "05-finishing")
    window.tabs.setCurrentIndex(2)
    simulation = window.simulation
    simulation.slider.setValue(len(simulation.frames)//2)
    save(window, "06-simulation-in-progress")
    simulation.slider.setValue(len(simulation.frames))
    save(window, "07-simulation-finished")
    simulation.change_view(1)
    simulation.slider.setValue(len(simulation.frames)//2)
    save(window, "08-rotational-stock-removal")
    simulation.slider.setValue(len(simulation.frames))
    save(window, "09-rotational-finished")
    window.tabs.setCurrentIndex(1)
    panel.change_view(1)
    save(window, "10-machining-stock-and-fixtures")


if __name__ == "__main__":
    main()
