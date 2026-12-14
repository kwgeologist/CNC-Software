"""Numerical and graphical regressions for sequential turning simulation."""
from dataclasses import replace
import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from shapely.geometry import box

from cnc_lathe.machining import Machining, Motion, Operation, Tool, Toolpath, generate, profile_stamp
from cnc_lathe.project import Line, Machine, Project
from cnc_lathe.stock_simulation import StockSimulation
from test_v030 import button, desktop, turning_project


def test_grooving_dimensions_and_depth_steps():
    project, _ = turning_project()
    tool = Tool(kind="Grooving", width=.125, insert="Square grooving", rear_clearance=0)
    project.machining = replace(project.machining, tools=(tool,))
    op = Operation("Groove", "Grooving", groove_center=.5, groove_width=.25, groove_radius=.72, depth=.1)
    path = generate(project, op)
    cut = [m for m in path.motions if m.kind == "Cut"]
    assert len(cut) == 6
    assert {m.end[0] for m in cut} == {.4375, .5625}
    assert max(m.start[1]-m.end[1] for m in cut) <= .1 + 1e-10
    assert min(m.end[1] for m in cut) == .72
    stock = StockSimulation(project.machining, {0: path})
    result = stock.seek(len(stock.events))
    removed = stock.original.difference(result)
    assert removed.bounds == pytest.approx((.375, .72, .625, 1))
    assert removed.area == pytest.approx(.25*.28)
    with pytest.raises(ValueError, match="fit the insert"):
        generate(project, replace(op, groove_width=.1))


def test_threading_is_offline_with_pitch_depth_and_spring_passes():
    project, _ = turning_project()
    tool = Tool(kind="External threading", insert="V threading", rear_clearance=0)
    project.machining = replace(project.machining, tools=(tool,))
    op = Operation("Fine thread", "Threading", thread_start=1, thread_end=-1, thread_pitch=.1,
                   thread_crest=.8, thread_depth=.05, depth=.03, thread_spring=2, thread_rpm=120)
    path = generate(project, op)
    thread = [m for m in path.motions if m.kind == "Thread"]
    assert len(thread) == 5
    assert all(m.pitch == .1 and m.feed == 12 for m in thread)
    assert [m.end[1] for m in thread][-3:] == [.75]*3
    state = StockSimulation(project.machining, {0: path})
    remaining = state.seek(len(state.events))
    assert state.original.difference(remaining).intersection(box(-.99, .7, .99, .8)).area > .01
    assert any("synchronization" in warning for warning in path.warnings)
    with pytest.raises(ValueError, match="cut direction"):
        generate(project, replace(op, thread_start=-1, thread_end=1))


def test_sequence_stock_and_diagnostics():
    project, _ = turning_project()
    tool = Tool(nose=.04, edge_height=.2, rear_clearance=0)
    first = Toolpath("Face", tool, (), (Motion((0, 1), (0, .5), "Cut", 1),), (), "Facing")
    second = Toolpath("Traverse", tool, (), (Motion((-.6, .75), (.6, .75), "Rapid", 1),
                                              Motion((3.2, .75), (4.2, .75), "Rapid", 1)), (), "Facing")
    state = StockSimulation(project.machining, {1: first, 3: second})
    start = state.original.area
    mid = state.interim(.5)
    assert 0 < start-mid.area
    assert start > state.seek(1).area
    assert state.seek(3).equals(state.operation_stock[1])
    assert state.operation_stock[1].equals(state.operation_stock[3])
    assert any(d.event == 1 and "Rapid intersects" in d.message for d in state.diagnostics)
    assert any(d.event == 2 and "Travel limit" in d.message for d in state.diagnostics)
    assert any(d.event == 2 and "workholding" in d.message for d in state.diagnostics)
    assert state.seek(0).area == start
    state.seek(3)
    assert sum("Rapid intersects" in d.message for d in state.diagnostics) == 1


def test_wagon_spoke_recess_trace_and_stock_progress():
    points = json.loads((Path(__file__).parent/"fixtures/wagon-spoke-profile.json").read_text())
    lines = [Line(*a, *b) for a, b in zip(points, points[1:])]
    indices = tuple(range(len(lines)))
    project = Project(lines, Machine("radius", "x", 1, -1))
    rough = Operation("Rough", "External roughing", rough_cleanup=True, profile=indices,
                      profile_stamp=profile_stamp(lines, indices))
    finish = replace(rough, kind="External finishing", name="Finish")
    rough_path = generate(project, rough)
    results = []
    for trace in (False, True):
        path = generate(project, replace(finish, trace_recesses=trace))
        reversed_cuts = sum(m.end[0]>m.start[0]+1e-6 for m in path.motions if m.kind == "Cut")
        assert bool(reversed_cuts) == trace
        sim = StockSimulation(project.machining, {0: rough_path, 1: path})
        remaining = sim.seek(len(sim.events))
        assert remaining.area < sim.operation_stock[0].area < sim.original.area
        z0, _, z1, _ = sim.target.bounds
        residual = remaining.difference(sim.target).intersection(box(z0, 0, z1, 1.25)).area
        results.append(residual)
    assert results[1] < results[0]


def test_dedicated_simulation_controls(desktop):
    window = desktop
    project, operation = turning_project()
    project.machining = replace(project.machining, operations=(operation,))
    window.change_project(project)
    window.tabs.setCurrentIndex(1)
    QTest.mouseClick(button(window.machining, "Generate Toolpaths"), Qt.MouseButton.LeftButton)
    window.tabs.setCurrentIndex(2)
    panel = window.simulation
    assert window.stack.currentWidget() is panel
    assert len(panel.frames) > 3
    QTest.mouseClick(button(panel, "Step"), Qt.MouseButton.LeftButton)
    assert panel.slider.value() == 1
    panel.speed.setCurrentIndex(panel.speed.count()-1)
    QTest.mouseClick(button(panel, "Play"), Qt.MouseButton.LeftButton)
    assert panel.timer.isActive()
    QTest.mouseClick(button(panel, "Pause"), Qt.MouseButton.LeftButton)
    assert not panel.timer.isActive()
    panel.slider.setValue(len(panel.frames))
    assert panel.state.remaining.area < panel.state.original.area
    assert panel.diagnostics.count()
    item = panel.diagnostics.item(0)
    panel.diagnostics.itemActivated.emit(item)
    assert panel.playhead == item.data(Qt.ItemDataRole.UserRole)+1
    panel.passes.setCurrentIndex(1)
    assert len(panel.frames) < len(panel.state.events)
    QTest.mouseClick(button(panel, "Restart"), Qt.MouseButton.LeftButton)
    assert panel.playhead == 0
    panel.view.set_true_scale(True)
    panel.view.grab()
    assert panel.view.camera[1] == panel.view.camera[2]
    window.change_project(replace(project, machining=Machining()))
    assert not panel.frames


def test_schema5_project_migrates_and_keeps_machining_state(tmp_path):
    project, operation = turning_project()
    project.machining = replace(project.machining, operations=(operation,))
    prior = tmp_path/"prior.lathe.json"
    project.save(prior)
    data = json.loads(prior.read_text())
    data["schema_version"] = 5
    old_operation = data["machining"]["operations"][0]
    for key in list(old_operation):
        if key in ("rough_cleanup", "trace_recesses") or key.startswith(("groove_", "thread_")):
            old_operation.pop(key)
    for tool in data["machining"]["tools"]:
        tool.pop("insert")
        tool.pop("edge_height")
    prior.write_text(json.dumps(data))
    reopened = Project.load(prior)
    assert reopened == project
    assert generate(reopened, reopened.machining.operations[0]).motions
    reopened.save(prior)
    assert json.loads(prior.read_text())["schema_version"] == 6
