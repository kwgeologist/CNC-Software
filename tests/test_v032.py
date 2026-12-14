"""Rotational rendering consumes the section without modifying verification data."""
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon, box

from cnc_lathe.machining import Operation, generate, profile_stamp
from cnc_lathe.project import Line, Machine, Project
from cnc_lathe.stock_simulation import StockSimulation, recess_preflight
from cnc_lathe.turning_view import revolved_mesh
from test_v030 import desktop, turning_project


def test_rotational_mesh_preserves_nonconvex_section_dimensions():
    shell = Polygon([(0, 0), (5, 0), (5, 1), (3, 1), (3, .55), (2, .55), (2, 1), (0, 1)],
                    holes=[[(.5, .2), (1, .2), (1, .3), (.5, .3)]])
    faces, normals = revolved_mesh(shell, 48)
    points = faces.reshape(-1, 3)
    radial = np.linalg.norm(points[:, 1:], axis=1)
    assert set(np.round(radial, 6)) == {0, .2, .3, .55, 1}
    assert set(points[:, 0]) == {0, .5, 1, 2, 3, 5}
    assert np.linalg.norm(normals, axis=1) == pytest.approx(np.ones(len(normals)))
    assert revolved_mesh(box(0, 0, 0, 0).difference(box(-1, -1, 1, 1)))[0].shape == (0, 4, 3)


def test_views_share_replay_and_preserve_numerical_results(desktop):
    project, operation = turning_project()
    project.machining = replace(project.machining, operations=(operation,))
    desktop.change_project(project)
    desktop.tabs.setCurrentIndex(1)
    desktop.machining.calculate()
    desktop.tabs.setCurrentIndex(2)
    sim = desktop.simulation
    sim.slider.setValue(len(sim.frames)//2)
    area = sim.state.remaining.area
    motion = sim.state.frame
    sim.change_view(1)
    assert sim.rotational.last_sections[0].area == pytest.approx(area)
    assert not sim.rotational.grab().isNull()
    sim.toggle_paths(True)
    assert sim.rotational.paths
    sim.rotational.orient("Spindle end")
    sim.change_view(0)
    assert sim.state.frame == motion and sim.state.remaining.area == area
    sim.slider.setValue(len(sim.frames))
    independent = StockSimulation(project.machining, desktop.machining.paths)
    assert sim.state.remaining.equals(independent.seek(len(independent.events)))
    sim.categories.setCurrentText("Overcut")
    assert all(sim.diagnostics.item(i).isHidden() or "OVERCUT" in sim.diagnostics.item(i).text()
               for i in range(sim.diagnostics.count()))


def test_spoke_recess_reports_modeled_insertion_and_can_reject():
    points = json.loads((Path(__file__).parent/"fixtures/wagon-spoke-profile.json").read_text())
    lines = [Line(*a, *b) for a, b in zip(points, points[1:])]
    project = Project(lines, Machine("radius", "x", 1, -1))
    indices = tuple(range(len(lines)))
    op = Operation("Recess", "External finishing", trace_recesses=True, profile=indices,
                   profile_stamp=profile_stamp(lines, indices))
    path = generate(project, op)
    insert, support = recess_preflight(path)
    assert insert > .002 and support >= 0
    assert any("Recess accessibility check" in message for message in path.warnings)
    with pytest.raises(ValueError, match="Recess accessibility check"):
        generate(project, replace(op, strict_recess=True))
    assert generate(project, replace(op, trace_recesses=False, strict_recess=True)).motions
