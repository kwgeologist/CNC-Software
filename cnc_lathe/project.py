"""Versioned, inch-based drawing model independent of Qt."""
from dataclasses import asdict, dataclass, field, replace
import json
import math
import os
from pathlib import Path
import tempfile

from cnc_lathe.appearance import Appearance, WEIGHTS, appearance_field
from cnc_lathe.job import Job
from cnc_lathe.lettering import Lettering
from cnc_lathe.reference_image import ReferenceImage
from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.machining import Machining


@dataclass(frozen=True)
class Line:
    z1: float
    x1: float
    z2: float
    x2: float
    layer: str = "Drawing"
    group: str | None = field(default=None, kw_only=True)
    appearance: Appearance = appearance_field()
    name: str = field(default="", kw_only=True)
    uid: str | None = field(default=None, kw_only=True)

    def __post_init__(self):
        if not all(type(value) in (float, int) and math.isfinite(value)
                   for value in (self.z1, self.x1, self.z2, self.x2)):
            raise ValueError("Coordinates must be finite numbers.")
        if (self.z1, self.x1) == (self.z2, self.x2):
            raise ValueError("A line needs two distinct endpoints.")


@dataclass(frozen=True)
class Dimension(Line):
    offset: float = 0.35
    mode: str = field(default="linear", kw_only=True)
    vertex: tuple[float, float] | None = field(default=None, kw_only=True)
    source_uid: str | None = field(default=None, kw_only=True)

    def __post_init__(self):
        super().__post_init__()
        if type(self.offset) not in (float, int) or not math.isfinite(self.offset) or self.offset == 0:
            raise ValueError("Enter a nonzero finite dimension offset.")
        if self.mode not in ("linear", "radius", "diameter", "angular"):
            raise ValueError("Unsupported dimension mode.")
        if self.mode == "angular":
            if (self.vertex is None or len(self.vertex) != 2 or not all(math.isfinite(v) for v in self.vertex)
                    or tuple(self.vertex) in ((self.z1, self.x1), (self.z2, self.x2))):
                raise ValueError("An angular dimension needs a distinct finite vertex.")
            object.__setattr__(self, "vertex", tuple(self.vertex))
        elif self.vertex is not None:
            raise ValueError("Only angular dimensions have a third point.")

    @property
    def angles(self):
        x, y = self.vertex
        first = math.degrees(math.atan2(self.x1-y, self.z1-x))
        second = math.degrees(math.atan2(self.x2-y, self.z2-x))
        return first, (second-first+180) % 360-180

    @property
    def measurement(self):
        if self.mode == "angular":
            return abs(self.angles[1])
        return self.length * (2 if self.mode == "diameter" else 1)

    @property
    def length(self):
        return math.hypot(self.z2 - self.z1, self.x2 - self.x1)


@dataclass
class Machine:
    x_mode: str = "unconfirmed"
    axial_axis: str = "unconfirmed"
    axial_sign: int = 1
    radial_sign: int = 1

    def __post_init__(self):
        if self.x_mode not in ("unconfirmed", "radius", "diameter"):
            raise ValueError("Invalid X-axis mode.")
        if self.axial_axis not in ("unconfirmed", "x", "y"):
            raise ValueError("Invalid CAD axial direction.")
        if self.axial_sign not in (-1, 1) or self.radial_sign not in (-1, 1):
            raise ValueError("Invalid axis sign.")

    def machining_coordinates(self, x, y):
        """Map CAD XY inches to axial Z and physical radius X."""
        if self.axial_axis == "unconfirmed":
            raise ValueError("Choose a CAD-to-lathe axis mapping first.")
        axial, radial = (x, y) if self.axial_axis == "x" else (y, x)
        return axial * self.axial_sign, radial * self.radial_sign


@dataclass(frozen=True)
class Layer:
    name: str = "Drawing"
    visible: bool = True
    locked: bool = False
    color: str | None = None
    style: str = "Solid"
    weight: int = 0

    def __post_init__(self):
        import re
        if not isinstance(self.name, str) or not self.name.strip() or any(c in self.name for c in '<>/\\":;?*|='):
            raise ValueError("Invalid layer name.")
        if type(self.visible) is not bool or type(self.locked) is not bool:
            raise ValueError("Invalid layer flags.")
        if self.color is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color):
            raise ValueError("Invalid layer color.")
        if self.style not in ("Solid", "Dash", "Dot"):
            raise ValueError("Invalid layer line style.")
        if type(self.weight) is not int or self.weight not in WEIGHTS:
            raise ValueError("Invalid layer lineweight.")


@dataclass
class Project:
    lines: list[Line | Curve | Bezier | ReferenceImage | Lettering] = field(default_factory=list)
    machine: Machine = field(default_factory=Machine)

    job: Job = field(default_factory=Job)
    layers: list[Layer] = field(default_factory=lambda: [Layer()])
    active_layer: str = "Drawing"
    machining: Machining = field(default_factory=Machining)

    def __post_init__(self):
        names = {layer.name for layer in self.layers}
        if len({name.casefold() for name in names}) != len(self.layers) or self.active_layer not in names:
            raise ValueError("Invalid or duplicate project layers.")
        if any(entity.layer not in names for entity in self.lines):
            raise ValueError("An entity refers to a missing layer.")
        sources = {}
        entities = []
        for entity in self.lines:
            uid = getattr(entity, "uid", None)
            if uid and not isinstance(entity, Dimension):
                if uid in sources:
                    entity = replace(entity, uid=None)
                else:
                    sources[uid] = entity
            entities.append(entity)
        for index, entity in enumerate(entities):
            if not isinstance(entity, Dimension) or not entity.source_uid:
                continue
            source = sources.get(entity.source_uid)
            if type(source) is Line and entity.mode == "linear":
                entities[index] = replace(entity, z1=source.z1, x1=source.x1, z2=source.z2, x2=source.x2)
            elif isinstance(source, Curve) and source.major == source.minor and entity.mode in ("radius", "diameter"):
                x, y = source.point(source.start + source.sweep/2)
                entities[index] = replace(entity, z1=source.z1, x1=source.x1, z2=x, x2=y)
            else:
                entities[index] = replace(entity, source_uid=None)
        self.lines = entities

    @classmethod
    def load(cls, path: Path):
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int or raw["schema_version"] not in (1, 2, 3, 4, 5, 6):
            raise ValueError("Unsupported project schema.")
        if raw.get("units") != "in":
            raise ValueError("Expected inch-based coordinates.")
        entities = [decode_entity(entry) for entry in raw["lines"]]
        return cls(entities, Machine(**raw["machine"]),
                   Job(**raw["job"]) if raw["schema_version"] >= 2 else Job(),
                   [Layer(**entry) for entry in raw["layers"]] if raw["schema_version"] >= 3 else [Layer()],
                   raw.get("active_layer", "Drawing"),
                   Machining.load(raw["machining"]) if raw["schema_version"] >= 5 else Machining())

    def save(self, path: Path):
        data = {"schema_version": 6, "units": "in", **asdict(self)}
        data["lines"] = [encode_entity(entity) for entity in self.lines]
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(data, stream, indent=2, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


ENTITY_TYPES = {"line": Line, "curve": Curve, "dimension": Dimension, "bezier": Bezier,
                "reference_image": ReferenceImage, "lettering": Lettering}


def decode_entity(entry):
    parameters = dict(entry)
    kind = parameters.pop("entity", "line")
    if "appearance" in parameters:
        parameters["appearance"] = Appearance(**parameters["appearance"])
    if kind not in ENTITY_TYPES:
        raise ValueError(f"Unsupported entity type {kind}.")
    if "name" in parameters and not isinstance(parameters["name"], str):
        raise ValueError("A vector name must be text.")
    return ENTITY_TYPES[kind](**parameters)


def encode_entity(entity):
    kind = next(key for key, cls in ENTITY_TYPES.items() if type(entity) is cls)
    entry = dict(asdict(entity), entity=kind)
    if not entity.name:
        entry.pop("name")
    return entry
