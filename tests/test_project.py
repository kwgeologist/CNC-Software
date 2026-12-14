import json

import pytest

from cnc_lathe.project import Line, Machine, Project


def test_project_round_trip(tmp_path):
    original = Project([Line(-10.95871184449532, 0.375028156552617, 0, 0.5)], Machine("diameter"))
    path = tmp_path / "spoke.lathe.json"
    original.save(path)
    assert Project.load(path) == original
    assert json.loads(path.read_text())["units"] == "in"


@pytest.mark.parametrize("coordinates", [(0, 0, 0, 0), (float("nan"), 0, 1, 0), ("0", 0, 1, 0)])
def test_invalid_line(coordinates):
    with pytest.raises(ValueError):
        Line(*coordinates)


def test_new_project_leaves_controller_mode_unconfirmed():
    assert Project().machine.x_mode == "unconfirmed"


def test_unsupported_schema(tmp_path):
    path = tmp_path / "future.lathe.json"
    path.write_text('{"schema_version": 99}')
    with pytest.raises(ValueError, match="Unsupported project schema"):
        Project.load(path)


def test_interrupted_save_preserves_previous_file(tmp_path, monkeypatch):
    path = tmp_path / "original.lathe.json"
    original = Project([Line(0, 0, 1, 1)])
    original.save(path)

    def fail_replace(self, destination):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr(type(path), "replace", fail_replace)
    with pytest.raises(OSError, match="simulated replacement failure"):
        Project().save(path)
    assert Project.load(path) == original
    assert list(tmp_path.iterdir()) == [path]
