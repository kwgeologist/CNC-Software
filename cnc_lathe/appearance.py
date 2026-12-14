"""Entity drawing overrides. None inherits the containing layer."""
from dataclasses import dataclass, field
import re


WEIGHTS = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90,
           100, 106, 120, 140, 158, 200, 211)


@dataclass(frozen=True)
class Appearance:
    color: str | None = None
    style: str | None = None
    weight: int | None = None

    def __post_init__(self):
        if self.color is not None and (not isinstance(self.color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color)):
            raise ValueError("Invalid entity color.")
        if self.style not in (None, "Solid", "Dash", "Dot"):
            raise ValueError("Invalid entity line style.")
        if self.weight is not None and (type(self.weight) is not int or self.weight not in WEIGHTS):
            raise ValueError("Unsupported DXF lineweight.")


def appearance_field():
    return field(default_factory=Appearance, kw_only=True)
