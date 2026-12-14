"""Embedded drawing references with explicit placement and image-space operations."""
from dataclasses import dataclass, field, replace
from math import cos, isfinite, radians, sin
import base64


from cnc_lathe.appearance import Appearance, appearance_field


@dataclass(frozen=True)
class ReferenceImage:
    z1: float
    x1: float
    width: float
    height: float
    png: str
    rotation: float = 0
    flipped: bool = False
    layer: str = "Drawing"
    group: str | None = field(default=None, kw_only=True)
    appearance: Appearance = appearance_field()
    name: str = field(default="", kw_only=True)

    def __post_init__(self):
        if not all(isfinite(value) for value in (self.z1, self.x1, self.width, self.height, self.rotation)):
            raise ValueError("Image placement values must be finite.")
        if min(self.width, self.height) <= 0:
            raise ValueError("Image dimensions must be positive.")
        if not isinstance(self.png, str) or not self.png.startswith("iVBORw0KGgo") or len(self.png) > 30_000_000:
            raise ValueError("Expected an embedded PNG within the reference-image size limit.")

    @property
    def kind(self):
        return "Reference image"

    def point(self, u, v):
        angle = radians(self.rotation)
        x, y = u * self.width, v * self.height * (1 if self.flipped else -1)
        return self.z1 + x*cos(angle) - y*sin(angle), self.x1 + x*sin(angle) + y*cos(angle)

    @property
    def z2(self):
        return self.point(1, 1)[0]

    @property
    def x2(self):
        return self.point(1, 1)[1]

    @property
    def bounds(self):
        x, y = zip(*(self.point(u, v) for u, v in ((0, 0), (0, 1), (1, 0), (1, 1))))
        return min(x), min(y), max(x), max(y)

    def move(self, dx, dy):
        return replace(self, z1=self.z1 + dx, x1=self.x1 + dy)

    def rotate(self, degrees):
        angle = radians(degrees)
        return replace(self, z1=self.z1*cos(angle) - self.x1*sin(angle),
                       x1=self.z1*sin(angle) + self.x1*cos(angle), rotation=self.rotation + degrees)

    def mirror(self):
        return replace(self, x1=-self.x1, rotation=-self.rotation, flipped=not self.flipped)

    def scale(self, factor):
        return replace(self, z1=self.z1*factor, x1=self.x1*factor, width=self.width*abs(factor),
                       height=self.height*abs(factor), rotation=self.rotation + (180 if factor < 0 else 0))


def image_to_png(image):
    from PySide6.QtCore import QBuffer, QIODevice

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise ValueError("Could not encode reference image.")
    return base64.b64encode(bytes(buffer.data())).decode("ascii")


def load_image(entity):
    from PySide6.QtGui import QImage

    try:
        png = base64.b64decode(entity.png, validate=True)
    except ValueError as error:
        raise ValueError("Invalid embedded reference image.") from error
    image = QImage.fromData(png, "PNG")
    if image.isNull():
        raise ValueError("Could not decode embedded reference image.")
    return image


def crop_image(entity, left, top, width, height):
    image = load_image(entity)
    w, h = image.width(), image.height()
    if min(left, top) < 0 or min(width, height) < 1 or left+width > w or top+height > h:
        raise ValueError("Crop rectangle must be inside the source image.")
    x, y = entity.point(left/w, top/h)
    return replace(entity, z1=x, x1=y, width=entity.width*width/w, height=entity.height*height/h,
                   png=image_to_png(image.copy(left, top, width, height)))


def trace_image(entity, threshold=128):
    """Trace the silhouette of a dark-on-light reference as planar closed outlines."""
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from shapely.geometry import box
    from shapely.ops import unary_union
    from cnc_lathe.geometry import segments

    image = load_image(entity).scaled(384, 384, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = image.width(), image.height()
    pixels = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(h, image.bytesPerLine())[:, :w*4].reshape(h, w, 4)
    luma = pixels[:, :, :3].astype(np.uint16).sum(axis=2)
    mask = (luma < threshold*3) & (pixels[:, :, 3] >= 128)
    runs = []
    for row, scan in enumerate(mask):
        transitions = np.flatnonzero(np.diff(np.r_[False, scan, False]))
        runs.extend(box(x, row, end, row+1) for x, end in zip(transitions[::2], transitions[1::2]))
    if not runs:
        raise ValueError("No dark silhouette was found at this threshold.")
    region = unary_union(runs).simplify(.35, preserve_topology=True)
    polygons = getattr(region, "geoms", (region,))
    return [edge for polygon in polygons for ring in (polygon.exterior, *polygon.interiors)
            for edge in segments((entity.point(x/w, y/h) for x, y in ring.coords), layer=entity.layer)]
