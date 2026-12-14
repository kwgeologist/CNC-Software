"""Editable drawing lettering and conversion to CAD primitives."""
from dataclasses import dataclass, field, replace
from functools import lru_cache
from math import copysign, cos, degrees, isfinite, radians, sin


from cnc_lathe.appearance import Appearance, appearance_field


@dataclass(frozen=True)
class Lettering:
    z1: float
    x1: float
    text: str
    height: float
    family: str = "Sans Serif"
    rotation: float = 0
    spacing: float = 0
    width_limit: float = 0
    curvature: float = 0
    reflected: bool = False
    curve_radius: float = 0
    height_limit: float = field(default=0, kw_only=True)
    guide_points: tuple = field(default=(), kw_only=True)
    style_name: str = field(default="", kw_only=True)
    layer: str = "Drawing"
    group: str | None = field(default=None, kw_only=True)
    appearance: Appearance = appearance_field()
    name: str = field(default="", kw_only=True)

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip() or len(self.text) > 1500:
            raise ValueError("Enter between 1 and 1,500 text characters.")
        if not all(isfinite(value) for value in (self.z1, self.x1, self.height, self.rotation, self.spacing,
                                                 self.width_limit, self.curvature, self.curve_radius, self.height_limit)):
            raise ValueError("Text dimensions must be finite.")
        if self.height <= 0 or min(self.width_limit, self.curve_radius, self.height_limit) < 0 or abs(self.curvature) > 360:
            raise ValueError("Text height must be positive and arc angle within ±360°.")

        points = tuple(tuple(p) for p in self.guide_points)
        if points and (len(points) < 2 or len(points) > 20001 or any(
                len(p) != 2 or not all(isfinite(value) for value in p) for p in points)):
            raise ValueError("Invalid text guide geometry.")
        object.__setattr__(self,"guide_points",points)

    @property
    def kind(self):
        return "Text"

    @property
    def z2(self):
        return self.bounds[2]

    @property
    def x2(self):
        return self.bounds[3]

    @property
    def bounds(self):
        bounds = lettering_path(self).boundingRect()
        return bounds.left(), -bounds.bottom(), bounds.right(), -bounds.top()

    def move(self, dx, dy):
        return replace(self, z1=self.z1+dx, x1=self.x1+dy)

    def rotate(self, degrees):
        angle = radians(degrees)
        return replace(self, z1=self.z1*cos(angle)-self.x1*sin(angle),
                       x1=self.z1*sin(angle)+self.x1*cos(angle), rotation=self.rotation+degrees)

    def mirror(self):
        return replace(self, x1=-self.x1, rotation=-self.rotation, reflected=not self.reflected)

    def scale(self, factor):
        return replace(self, z1=self.z1*factor, x1=self.x1*factor, height=self.height*abs(factor),
                       width_limit=self.width_limit*abs(factor), spacing=self.spacing*abs(factor),
                       curve_radius=self.curve_radius*abs(factor), height_limit=self.height_limit*abs(factor),
                       guide_points=tuple((x*abs(factor),y*abs(factor)) for x,y in self.guide_points),
                       rotation=self.rotation + (180 if factor < 0 else 0))


GENERIC_FONT_FAMILIES = {"", "sans serif", "sans-serif", "serif", "monospace"}


@lru_cache(maxsize=1)
def installed_font_families():
    """Platform-registered scalable families, including installed TrueType fonts."""
    from PySide6.QtGui import QFontDatabase

    return tuple(sorted({family for family in QFontDatabase.families()
                         if QFontDatabase.isScalable(family)}, key=str.casefold))


def font_available(family):
    return family.casefold() in GENERIC_FONT_FAMILIES or any(
        item.casefold() == family.casefold() for item in installed_font_families())


def make_lettering_font(family, style_name):
    from PySide6.QtGui import QFont, QFontDatabase

    if font_available(family):
        styles = QFontDatabase.styles(family)
        if style_name and style_name in styles:
            return QFontDatabase.font(family, style_name, 12)
        return QFont(family)
    return QFont("Sans Serif")


def lettering_path(entity):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath, QTransform

    path = QPainterPath()
    font = make_lettering_font(entity.family, entity.style_name)
    font.setPixelSize(1000)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, entity.spacing*1000/entity.height)
    metrics = QFontMetricsF(font)
    scale = entity.height / metrics.capHeight()
    for row,line in enumerate(entity.text.splitlines()):
        path.addText(QPointF(0, row*metrics.lineSpacing()), font, line)
    if entity.height_limit:
        scale = min(scale, entity.height_limit / max(path.boundingRect().height(),1))
    pose = QTransform().translate(entity.z1, -entity.x1).rotate(-entity.rotation)
    if entity.reflected:
        pose.scale(1, -1)
    x_scale = scale
    if entity.width_limit:
        x_scale = min(scale, entity.width_limit / max(path.boundingRect().width(), 1))
    if entity.guide_points:
        from bisect import bisect_right
        from math import atan2, dist

        guide = entity.guide_points
        stations = [0.0]
        for a,b in zip(guide,guide[1:]):
            stations.append(stations[-1]+dist(a,b))
        x_scale = min(x_scale,stations[-1]/max(metrics.horizontalAdvance(entity.text),1))
        distance = 0.0
        curved = QPainterPath()
        for character in entity.text:
            index = min(len(guide)-2,bisect_right(stations,distance)-1)
            x,y = guide[index]
            dx,dy = guide[index+1][0]-x,guide[index+1][1]-y
            step = stations[index+1]-stations[index]
            fraction = (distance-stations[index])/step if step else 0
            position = QTransform().translate(x+fraction*dx,-y-fraction*dy).rotate(-degrees(atan2(dy,dx)))
            glyph = QPainterPath()
            glyph.addText(QPointF(0,0),font,character)
            curved.addPath(position.scale(x_scale,scale).map(glyph))
            distance += metrics.horizontalAdvance(character)*x_scale
        return pose.map(curved)
    if not entity.curvature:
        return pose.scale(x_scale, scale).map(path)
    arc = radians(entity.curvature)
    total = max(metrics.horizontalAdvance(entity.text), 1) * x_scale
    radius = copysign(entity.curve_radius, arc) if entity.curve_radius else total / arc
    curved = QPainterPath()
    distance = 0
    for character in entity.text:
        glyph = QPainterPath()
        glyph.addText(QPointF(0, 0), font, character)
        angle = distance / radius
        position = QTransform().translate(radius*sin(angle), -radius*(1-cos(angle))).rotate(-degrees(angle))
        curved.addPath(position.scale(x_scale, scale).map(glyph))
        distance += metrics.horizontalAdvance(character)*x_scale
    return pose.map(curved)


def outlined(entity):
    from cnc_lathe.curves import Bezier
    from cnc_lathe.project import Line

    path = lettering_path(entity)
    result = []
    index = 0
    previous = None

    def point(index):
        element = path.elementAt(index)
        return element.x, -element.y

    while index < path.elementCount():
        element = path.elementAt(index)
        current = point(index)
        if element.isCurveTo():
            control, end = point(index + 1), point(index + 2)
            result.append(Bezier(*previous, *current, *control, *end, layer=entity.layer, group=entity.group, appearance=entity.appearance))
            previous = end
            index += 3
        else:
            if element.isLineTo() and previous != current:
                result.append(Line(*previous, *current, layer=entity.layer, group=entity.group, appearance=entity.appearance))
            previous = current
            index += 1
    return result


def fit_lettering(entity, guide):
    """Compose editable text on straight, circular, elliptical, or cubic guides."""
    from math import atan2, degrees, dist, hypot, pi
    from cnc_lathe.curves import Bezier, Curve
    from cnc_lathe.geometry import flattened_curve
    from cnc_lathe.project import Line

    if len(entity.text.splitlines()) != 1:
        raise ValueError("Choose single-line text for fitting to a vector.")
    if type(guide) is Line:
        dx, dy = guide.z2 - guide.z1, guide.x2 - guide.x1
        return replace(entity, z1=guide.z1, x1=guide.x1, rotation=degrees(atan2(dy, dx)),
                       width_limit=hypot(dx, dy), curvature=0, curve_radius=0, guide_points=())
    if isinstance(guide, Curve) and guide.major == guide.minor:
        x, y = guide.point(guide.start)
        sign = 1 if guide.sweep > 0 else -1
        return replace(entity, z1=x, x1=y, rotation=guide.rotation + guide.start + sign*90,
                       width_limit=abs(guide.sweep)*pi/180*guide.major, curvature=guide.sweep, curve_radius=guide.major, guide_points=())
    if isinstance(guide,(Curve,Bezier)):
        outline = flattened_curve(guide, max(entity.height*1e-4,1e-7))
        x,y = outline[0]
        local = tuple((u-x,v-y) for u,v in outline)
        length = sum(dist(a,b) for a,b in zip(local,local[1:]))
        return replace(entity,z1=x,x1=y,rotation=0,curvature=0,curve_radius=0,
                       width_limit=length,guide_points=local)
    raise ValueError("Use a straight, elliptical, circular or cubic Bézier text guide.")
