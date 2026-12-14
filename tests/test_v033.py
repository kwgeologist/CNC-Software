"""Machining presentation and selected-movement regression coverage."""
from dataclasses import replace

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolButton

from cnc_lathe.machining import TOOL_TYPES, Tool
from cnc_lathe.machining_art import tool_solid
from cnc_lathe.machining_panel import StockDialog, ToolDialog
from cnc_lathe.stock_simulation import StockSimulation
from test_v030 import desktop, turning_project


def test_tool_and_stock_live_preview_leave_original_values(desktop):
    tool = Tool(kind="External threading")
    editor = ToolDialog((tool,), desktop)
    editor.show()
    before = tool_solid(editor.view.tool)
    editor.inputs.widgets["width"].setText(".24")
    editor.inputs.widgets["orientation"].setCurrentIndex(1)
    after = tool_solid(editor.view.tool)
    assert editor.view.tool.width == .24
    assert editor.tools[0] == tool
    assert any(not np.array_equal(a, b) for (a, _), (b, _) in zip(before, after))
    solid_signatures = [tuple(tuple(face.flatten()) for face, _ in tool_solid(Tool(kind=kind))) for kind in TOOL_TYPES]
    assert len(set(solid_signatures)) == len(TOOL_TYPES)
    editor.close()
    stock = desktop.project.machining.stock
    setup = StockDialog(stock, desktop)
    setup.inputs.widgets["length"].setText("30")
    assert setup.view.stock.length == 30
    assert setup.view.last_sections[0].bounds[2]-setup.view.last_sections[0].bounds[0] == 30
    assert desktop.project.machining.stock == stock
    setup.reject()


def test_default_3d_and_diagnostic_highlight_use_the_selected_stock_frame(desktop):
    project, operation = turning_project()
    project.machining = replace(project.machining, operations=(operation,))
    desktop.change_project(project)
    desktop.tabs.setCurrentIndex(1)
    desktop.machining.calculate()
    desktop.tabs.setCurrentIndex(2)
    sim = desktop.simulation
    assert sim.views.currentWidget() is sim.rotational
    sim.slider.setValue(len(sim.frames))
    assert sim.diagnostics.count() > 0
    item = sim.diagnostics.item(0)
    event_index = item.data(Qt.ItemDataRole.UserRole)
    event = sim.state.events[event_index]
    sim.jump(item)
    assert sim.rotational.interference == (event.motion.start, event.motion.end)
    assert sim.view.highlight == (event.motion.start, event.motion.end)
    reference = StockSimulation(project.machining, desktop.machining.paths)
    assert sim.state.remaining.equals(reference.seek(event_index+1))
    assert not sim.rotational.grab().isNull()
    assert sim.rotational.mesh_segments == 48
    sim.rotational.zoom = 3.4
    sim.rotational.grab()
    assert sim.rotational.mesh_segments == 128
    assert sim.state.remaining.equals(reference.remaining)


def test_collapsing_parameters_keeps_draft_values(desktop):
    project, operation = turning_project()
    project.machining = replace(project.machining, operations=(operation,))
    desktop.change_project(project)
    desktop.tabs.setCurrentIndex(1)
    panel = desktop.machining
    panel.tree.setCurrentItem(panel.tree.topLevelItem(0))
    field = panel.inputs.widgets["feed"]
    field.setText("17.125")
    group = next(button for button in panel.findChildren(QToolButton, "sectionHeader")
                 if button.text() == "Cutting conditions")
    group.setChecked(False)
    assert not field.isVisible()
    assert panel.inputs.result().feed == 17.125
    group.setChecked(True)
    assert field.text() == "17.125"
