"""Persisted drawing-sheet settings, independent of the controller."""
from dataclasses import dataclass
from math import isfinite
import re

JOB_TYPES = ("Single Sided", "Double Sided", "Rotary")
Z_ZEROS = ("Material Surface", "Machine Bed")
MATERIALS = {"Plain": "#ffffff", "Hardwood": "#f1e0c6", "Softwood": "#fbefdb",
             "Aluminum": "#e3e9ed", "Custom": None}

DATUMS = {
    "upper-left": (0, 1),
    "upper-right": (1, 1),
    "center": (0.5, 0.5),
    "lower-left": (0, 0),
    "lower-right": (1, 0),
}


@dataclass(frozen=True)
class Job:
    width: float = 24
    height: float = 8
    units: str = "in"
    datum: str = "center"
    use_offset: bool = False
    offset_x: float = 0
    offset_y: float = 0
    paper: str = "#ffffff"
    workspace: str = "#dce2e7"
    vector: str = "#244971"
    grid: bool = True
    job_type: str = "Single Sided"
    thickness: float = .125
    z_zero: str = "Material Surface"
    scale_design: bool = False
    material: str = "Plain"

    def __post_init__(self):
        if self.units not in ("in", "mm") or self.datum not in DATUMS:
            raise ValueError("Unsupported drawing units or datum.")
        if self.job_type not in JOB_TYPES or self.z_zero not in Z_ZEROS or self.material not in MATERIALS:
            raise ValueError("Unsupported drawing job type, Z zero, or material.")
        for value in (self.width, self.height, self.thickness, self.offset_x, self.offset_y):
            if type(value) not in (int, float) or not isfinite(value):
                raise ValueError("Drawing dimensions and offsets must be finite numbers.")
        if not (0 < self.width <= 100000 and 0 < self.height <= 100000 and 0 < self.thickness <= 100000):
            raise ValueError("Drawing dimensions must be positive and at most 100,000 inches.")
        for color in (self.paper, self.workspace, self.vector):
            if not isinstance(color, str) or not re.fullmatch(r"#[\da-fA-F]{6}", color):
                raise ValueError("Invalid drawing color.")
        if type(self.grid) is not bool or type(self.use_offset) is not bool or type(self.scale_design) is not bool:
            raise ValueError("Invalid drawing options.")

    @property
    def display_scale(self):
        return 25.4 if self.units == "mm" else 1

    @property
    def sheet(self):
        """Sheet left and bottom in mathematical XY inches."""
        anchor_x, anchor_y = DATUMS[self.datum]
        x = self.offset_x if self.use_offset else 0
        y = self.offset_y if self.use_offset else 0
        return -anchor_x * self.width - x, -anchor_y * self.height - y


def design_for_job(lines, original, updated):
    """Fit the design proportionally about the drawing datum on an XY size change."""
    if not updated.scale_design or (original.width, original.height) == (updated.width, updated.height):
        return lines
    from cnc_lathe.geometry import move, scale

    factor = min(updated.width/original.width, updated.height/original.height)
    origin_x = original.offset_x if original.use_offset else 0
    origin_y = original.offset_y if original.use_offset else 0
    target_x = updated.offset_x if updated.use_offset else 0
    target_y = updated.offset_y if updated.use_offset else 0
    return [move(scale(move(entity, origin_x, origin_y), factor), -target_x, -target_y) for entity in lines]
