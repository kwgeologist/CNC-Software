"""Capture the v0.3.3 workspaces and the original machining icon collection."""
import argparse
from math import cos, sin
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QPointF, QSettings, QSize, Qt
from PySide6.QtWidgets import QApplication, QGridLayout, QLabel, QWidget

from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.machining import Machining, Operation, Tool, OPERATIONS, profile_stamp
from cnc_lathe.machining_art import control_icon
from cnc_lathe.machining_panel import StockDialog, ToolDialog, operation_icon
from cnc_lathe.project import Machine, Project


TOOLS = (
    Tool(name="OD turning · rhombic insert"),
    Tool("Facing · lead-angle holder", 2, "Facing", z_offset=.052),
    Tool("Grooving · narrow blade", 3, "Grooving", width=.095, insert="Square grooving", nose=.006),
    Tool("Threading · V insert", 4, "External threading", insert="V threading", x_offset=.008),
    Tool("Custom · round insert", 5, "Custom", nose=.027, width=.160),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("drawing", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    settings = QSettings(str(args.output/"capture.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.resize(1500, 920)
    lines, layers = read_drawing(args.drawing, assume_inches=True, flip_y=False)
    indices = tuple(range(len(lines)))
    stamp = profile_stamp(lines, indices)
    rough = Operation("Spoke · rough profile", "External roughing", profile=indices, profile_stamp=stamp, rough_cleanup=True)
    finish = replace(rough, name="Spoke · recess trace diagnostic", kind="External finishing", trace_recesses=True)
    demos = (
        Operation("Sample · end face", "Facing", tool=2, face_z=10.92, face_radius=.12),
        Operation("Sample · OD groove", "Grooving", tool=3, groove_center=-4.9, groove_width=.28, groove_radius=.32),
        Operation("Sample · external thread", "Threading", tool=4, thread_start=2.1, thread_end=.1,
                  thread_crest=.50, thread_depth=.045, thread_pitch=.125, depth=.025, thread_rpm=75),
    )
    project = Project(lines, Machine("radius", "x", 1, -1), layers=layers,
                      active_layer=layers[0].name, machining=Machining(tools=TOOLS, operations=(rough, finish)))
    window.project = project
    window.activate()
    window.show()
    window.tabs.setCurrentIndex(1)
    panel = window.machining
    panel.calculate()

    def save(widget, name):
        widget.show()
        app.processEvents()
        if not widget.grab().save(str(args.output/(name+".png"))):
            raise OSError(f"Could not save {name}")

    def focus(index):
        for row in range(panel.tree.topLevelItemCount()):
            panel.tree.topLevelItem(row).setCheckState(0, Qt.CheckState.Checked if row == index else Qt.CheckState.Unchecked)
        panel.tree.setCurrentItem(panel.tree.topLevelItem(index))

    focus(0)
    save(window, "01-machining-roughing")
    panel.change_view(1)
    save(window, "02-machining-3d")
    panel.change_view(0)
    focus(1)
    save(window, "03-finishing")

    stock = StockDialog(project.machining.stock, window)
    save(stock, "04-stock-setup")
    stock.close()
    tools = ToolDialog(TOOLS, window)
    for index, suffix in enumerate(("turning", "facing", "grooving", "threading", "custom")):
        tools.list.setCurrentRow(index)
        save(tools, f"{5+index:02}-tool-{suffix}")
    tools.close()

    window.tabs.setCurrentIndex(2)
    simulation = window.simulation
    simulation.slider.setValue(len(simulation.frames)//2)
    save(window, "10-simulation-3d-in-progress")
    simulation.change_view(0)
    save(window, "11-simulation-2d")
    simulation.slider.setValue(len(simulation.frames))
    simulation.categories.setCurrentText("Overcut")
    diagnostic = next(simulation.diagnostics.item(i) for i in range(simulation.diagnostics.count())
                      if not simulation.diagnostics.item(i).isHidden())
    simulation.diagnostics.setCurrentItem(diagnostic)
    simulation.jump(diagnostic)
    save(window, "12-diagnostic-2d-overcut")
    simulation.change_view(1)
    save(window, "13-diagnostic-3d-overcut")

    window.tabs.setCurrentIndex(1)
    panel.change_view(0)
    for index, operation in enumerate(demos, 14):
        window.change_project(replace(project, machining=replace(project.machining, operations=(operation,))))
        panel.calculate()
        if not panel.paths:
            raise RuntimeError(panel.notice.text())
        focus(0)
        save(window, f"{index}-{operation.kind.lower()}-path")
        window.tabs.setCurrentIndex(2)
        simulation.change_view(1)
        simulation.categories.setCurrentText("All findings")
        simulation.slider.setValue(len(simulation.frames))
        view = simulation.rotational
        view.orient("Isometric")
        view.zoom = 3.4
        stock_data = project.machining.stock
        scale = view.zoom*min((view.width()-80)/(stock_data.length+2.8*stock_data.radius),
                              (view.height()-90)/(stock_data.radius*6))
        axial = {"Facing": operation.face_z, "Grooving": operation.groove_center,
                 "Threading": (operation.thread_start+operation.thread_end)/2}[operation.kind]
        center = axial-(stock_data.start+stock_data.end)/2
        view.origin = QPointF(-center*cos(view.yaw)*scale,
                              -center*sin(view.yaw)*sin(view.pitch)*scale)
        save(window, f"{index}-{operation.kind.lower()}-simulation")
        window.tabs.setCurrentIndex(1)

    sheet = QWidget()
    sheet.resize(920, 380)
    sheet.setStyleSheet("QWidget { background: #eef4f8; color: #24445d; font-size: 14px; }")
    grid = QGridLayout(sheet)
    heading = QLabel("CNC Lathe CAD/CAM v0.3.3 · Machining icon contact sheet")
    heading.setStyleSheet("font-size: 23px; font-weight: 600;")
    grid.addWidget(heading, 0, 0, 1, 5)
    actions = ("Machine Setup…", "Stock Setup…", "Tool Library…", "Generate Toolpaths", "Fit view",
               "Play", "Pause", "Restart", "Step")
    entries = [(name, operation_icon(name)) for name in OPERATIONS]+[(name, control_icon(name)) for name in actions]
    for index, (label, icon) in enumerate(entries):
        row, col = divmod(index, 5)
        art = QLabel()
        art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        art.setPixmap(icon.pixmap(QSize(44, 44)))
        caption = QLabel(label)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(art, row*2+1, col)
        grid.addWidget(caption, row*2+2, col)
    save(sheet, "17-machining-icon-contact-sheet")
    window.dirty = False
    window.close()


if __name__ == "__main__":
    main()
