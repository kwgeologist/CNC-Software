"""Analytic CAD entities in inches, independent of display and machine mapping."""
from dataclasses import dataclass, field, replace
from math import cos, hypot, isfinite, radians, sin


from cnc_lathe.appearance import Appearance, appearance_field


@dataclass(frozen=True)
class Curve:
    z1: float
    x1: float
    major: float
    minor: float
    rotation: float = 0
    start: float = 0
    sweep: float = 360
    layer: str = "Drawing"
    group: str | None = field(default=None, kw_only=True)
    appearance: Appearance = appearance_field()
    name: str = field(default="", kw_only=True)
    uid: str | None = field(default=None, kw_only=True)

    def __post_init__(self):
        if not all(type(value) in (float, int) and isfinite(value) for value in
                   (self.z1, self.x1, self.major, self.minor, self.rotation, self.start, self.sweep)):
            raise ValueError("Curve values must be finite.")
        if min(self.major, self.minor) <= 0 or not 0 < abs(self.sweep) <= 360:
            raise ValueError("Radii must be positive, and sweep must be between −360° and 360°, excluding zero.")

    @property
    def kind(self):
        if abs(self.sweep) < 360:
            return "Arc" if self.major == self.minor else "Elliptical arc"
        return "Circle" if self.major == self.minor else "Ellipse"

    def point(self, angle):
        t, r = radians(angle), radians(self.rotation)
        u, v = self.major * cos(t), self.minor * sin(t)
        return self.z1 + u * cos(r) - v * sin(r), self.x1 + u * sin(r) + v * cos(r)

    @property
    def z2(self):
        return self.point(self.start + self.sweep)[0]

    @property
    def x2(self):
        return self.point(self.start + self.sweep)[1]

    @property
    def bounds(self):
        from math import atan2, degrees

        angle = radians(self.rotation)
        x = degrees(atan2(-self.minor * sin(angle), self.major * cos(angle)))
        y = degrees(atan2(self.minor * cos(angle), self.major * sin(angle)))
        candidates = [self.start, self.start + self.sweep]
        for candidate in (x, x + 180, y, y + 180):
            distance = (candidate - self.start) * (1 if self.sweep > 0 else -1)
            if distance % 360 <= abs(self.sweep):
                candidates.append(candidate)
        points = [self.point(t) for t in candidates]
        return (min(px for px, _ in points), min(py for _, py in points),
                max(px for px, _ in points), max(py for _, py in points))

    def move(self, dx, dy):
        return replace(self, z1=self.z1 + dx, x1=self.x1 + dy)

    def rotate(self, angle):
        t = radians(angle)
        return replace(self, z1=self.z1 * cos(t) - self.x1 * sin(t),
                       x1=self.z1 * sin(t) + self.x1 * cos(t), rotation=self.rotation + angle)

    def scale(self, factor):
        return replace(self, z1=self.z1 * factor, x1=self.x1 * factor,
                       major=self.major * abs(factor), minor=self.minor * abs(factor),
                       rotation=self.rotation + (180 if factor < 0 else 0))

    def mirror(self):
        return replace(self, x1=-self.x1, rotation=-self.rotation, start=-self.start, sweep=-self.sweep)


def arc_through(start, middle, end):
    x, y = start
    u, v = middle[0] - x, middle[1] - y
    p, q = end[0] - x, end[1] - y
    determinant = 2 * (u * q - v * p)
    if abs(determinant) <= 1e-12 * max(u*u + v*v, p*p + q*q):
        raise ValueError("Arc points must be distinct and noncollinear.")
    a, b = u*u + v*v, p*p + q*q
    cx, cy = x + (a*q - b*v) / determinant, y + (u*b - p*a) / determinant
    from math import atan2, degrees
    angles = [degrees(atan2(py - cy, px - cx)) for px, py in (start, middle, end)]
    sweep = (angles[2] - angles[0]) % 360
    if (angles[1] - angles[0]) % 360 > sweep:
        sweep -= 360
    radius = hypot(x - cx, y - cy)
    return Curve(cx, cy, radius, radius, start=angles[0], sweep=sweep)


@dataclass(frozen=True)
class Bezier:
    z1: float
    x1: float
    c1x: float
    c1y: float
    c2x: float
    c2y: float
    z2: float
    x2: float
    layer: str = "Drawing"
    group: str | None = field(default=None, kw_only=True)
    appearance: Appearance = appearance_field()
    name: str = field(default="", kw_only=True)

    def __post_init__(self):
        if not all(type(value) in (int, float) and isfinite(value) for point in self.points for value in point):
            raise ValueError("Bézier coordinates must be finite.")
        if len(set(self.points)) == 1:
            raise ValueError("A Bézier curve needs at least two distinct points.")

    @property
    def points(self):
        return ((self.z1, self.x1), (self.c1x, self.c1y), (self.c2x, self.c2y), (self.z2, self.x2))

    @property
    def kind(self):
        return "Cubic Bézier"

    def point(self, t):
        u = 1 - t
        weights = (u**3, 3*u*u*t, 3*u*t*t, t**3)
        return tuple(sum(weight * point[axis] for point, weight in zip(self.points, weights)) for axis in (0, 1))

    @property
    def bounds(self):
        from math import sqrt

        parameters = {0, 1}
        for a, b, c, d in zip(*self.points):
            qa, qb, qc = -a + 3*b - 3*c + d, 2*(a - 2*b + c), b - a
            if qa == 0:
                if qb:
                    parameters.add(-qc/qb)
            else:
                discriminant = qb*qb - 4*qa*qc
                if discriminant >= 0:
                    root = sqrt(discriminant)
                    parameters.update(((-qb - root)/(2*qa), (-qb + root)/(2*qa)))
        xs, ys = zip(*(self.point(t) for t in parameters if 0 <= t <= 1))
        return min(xs), min(ys), max(xs), max(ys)

    def transform(self, mapping):
        return Bezier(*(coordinate for point in self.points for coordinate in mapping(*point)), layer=self.layer, group=self.group, appearance=self.appearance, name=self.name)
