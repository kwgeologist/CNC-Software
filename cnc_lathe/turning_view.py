"""Orthographic XZ rotational display. Geometry is read-only presentation data."""
from math import cos, pi, sin

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from cnc_lathe.machining_art import dimension, shaded_faces, tool_solid


def revolved_mesh(section, segments=48):
    """Return surfaced quadrilaterals and outward normals for each XZ boundary."""
    bodies = [section]
    rings = []
    while bodies:
        body = bodies.pop()
        if body.is_empty:
            continue
        if body.geom_type == "Polygon":
            body = orient(body, sign=1)
            rings.extend((body.exterior, *body.interiors))
        elif hasattr(body, "geoms"):
            bodies.extend(body.geoms)
    edges = np.asarray([(a, b) for ring in rings for a, b in zip(ring.coords, list(ring.coords)[1:])
                        if a != b and max(a[1], b[1]) > 0], dtype=float).reshape(-1, 2, 2)
    theta = np.linspace(0, 2*pi, segments+1)
    directions = np.stack((np.cos(theta), np.sin(theta)), axis=1)
    z = np.broadcast_to(edges[:, :, :1, None], (len(edges), 2, segments+1, 1))
    radial = edges[:, :, 1, None, None]*directions[None, None, :, :]
    points = np.concatenate((z, radial), axis=-1)
    quads = np.stack((points[:, 0, :-1], points[:, 1, :-1], points[:, 1, 1:], points[:, 0, 1:]), axis=2)
    tangent = edges[:, 1]-edges[:, 0]
    middle = (theta[1:]+theta[:-1])/2
    normal = np.stack((np.broadcast_to(tangent[:, 1, None], (len(edges), segments)),
                       -tangent[:, 0, None]*np.cos(middle), -tangent[:, 0, None]*np.sin(middle)), axis=-1)
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-15)
    return quads.reshape(-1, 4, 3), normal.reshape(-1, 3)


def fixture_mesh(stock):
    left, right, r = stock.start, stock.end, stock.radius
    jaw = min(stock.chuck, .18*r)
    chuck = Polygon([(left-1.02*r, 0), (left-1.02*r, r*1.05), (left-.88*r, r*1.05),
                     (left-.88*r, r*1.36), (left-.72*r, r*1.55), (left-.59*r, r*1.55),
                     (left-.56*r, r*1.51), (left-.51*r, r*1.51), (left-.48*r, r*1.55),
                     (left-.12*r, r*1.55), (left, r*1.42), (left, r*1.21),
                     (left+jaw, r*1.17), (left+jaw, r), (left, r), (left, 0)])
    tail = Polygon([(right, 0), (right+.27*r, .32*r), (right+.48*r, .32*r),
                    (right+.53*r, .50*r), (right+.71*r, .50*r), (right+.74*r, .46*r),
                    (right+.84*r, .46*r), (right+.87*r, .55*r), (right+1.19*r, .55*r),
                    (right+1.25*r, .46*r), (right+1.25*r, 0)])
    return chuck, tail


def chuck_jaws(stock):
    """Three beveled jaw previews. Values are illustrative ratios of stock radius."""
    radius = stock.radius
    z = stock.start
    lo, hi = z-.24*radius, z+min(stock.chuck, .24*radius)
    inner, outer = .95*radius, 1.61*radius
    wedge = [(lo, inner), (hi, inner), (hi, 1.23*radius),
             (z-.03*radius, outer), (lo, outer)]
    faces = []
    for angle in (pi/6, 5*pi/6, 3*pi/2):
        layers = np.array([[(axial, radial*cos(angle)-side*sin(angle), radial*sin(angle)+side*cos(angle))
                            for axial, radial in wedge] for side in (-.19*radius, .19*radius)])
        faces.extend([layers[0], layers[1], *[
            np.array([layers[0, i-1], layers[0, i], layers[1, i], layers[1, i-1]])
            for i in range(len(wedge))]])
    return faces


class TurningView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(375, 260)
        self.stock = None
        self.point = None
        self.tool = None
        self.dimensions = False
        self.layers = []
        self.neutral = []
        self.fixture = []
        self.paths = ()
        self.interference = None
        self.show_paths = False
        self.show_analysis = True
        self.show_fixtures = True
        self.origin = QPointF()
        self.drag_start = None
        self.last_sections = ()
        self.mesh_segments = 0
        self.orient("Isometric")

    def orient(self, name):
        self.yaw, self.pitch = {"Isometric": (.37, .42), "Front": (0, 0),
                                "Top": (0, pi/2), "Spindle end": (pi/2, 0)}[name]
        self.zoom = 1
        self.origin = QPointF()
        self.update()

    def set_stock(self, stock):
        if stock != self.stock:
            self.stock = stock
            self.fixture = [(revolved_mesh(shape, 96), color) for shape, color in
                            zip(fixture_mesh(stock), ("#718597", "#8797a4"))] if stock else []

    def set_section(self, stock, excess, overcut, point, highlight=None):
        sections = (stock, excess, overcut)
        if not self.last_sections or any(a is not b for a, b in zip(sections, self.last_sections)):
            self.last_sections = sections
            self.mesh_segments = 0
        self.point = point
        self.interference = highlight
        self.update()

    def refresh_mesh(self):
        if not self.last_sections:
            return
        # Close-ups need more circumferential resolution. Keep replay and fit views responsive.
        segments = 128 if self.zoom >= 2.4 else 72 if self.zoom >= 1.5 else 48
        if self.mesh_segments == segments:
            return
        stock, excess, overcut = self.last_sections
        base = stock.difference(excess) if stock is not None and excess is not None else stock
        self.neutral = [(revolved_mesh(stock, segments), "#b4c7d3")] if stock is not None else []
        self.layers = [(revolved_mesh(section, segments), color) for section, color in
                       zip((base, excess, overcut), ("#b4c7d3", "#e1a04a", "#e55f62")) if section is not None]
        self.mesh_segments = segments

    def mousePressEvent(self, event):
        self.drag_start = event.position()

    def mouseMoveEvent(self, event):
        if self.drag_start is None:
            return
        delta = event.position()-self.drag_start
        self.drag_start = event.position()
        if event.buttons() & Qt.MouseButton.MiddleButton or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.origin += delta
        else:
            self.yaw += delta.x()*.009
            self.pitch += delta.y()*.009
        self.update()

    def mouseReleaseEvent(self, event):
        self.drag_start = None

    def wheelEvent(self, event):
        self.zoom = np.clip(self.zoom*(1.18 if event.angleDelta().y() > 0 else 1/1.18), .25, 20)
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            gradient = QLinearGradient(0, 0, 0, self.height())
            gradient.setColorAt(0, QColor("#172532"))
            gradient.setColorAt(.58, QColor("#263c4c"))
            gradient.setColorAt(1, QColor("#334a59"))
            painter.fillRect(self.rect(), gradient)
            painter.setPen(QColor("#d6e6f3"))
            painter.drawText(16, 24, "ROTATIONAL STOCK  /  XZ SECTION")
            painter.drawText(16, self.height()-14, "Drag to rotate  ·  Shift-drag to pan  ·  Wheel to zoom")
            if not self.stock:
                return
            self.refresh_mesh()
            s = self.stock
            center_z = (s.start+s.end)/2
            right = np.array([cos(self.yaw), 0, -sin(self.yaw)])
            up = np.array([-sin(self.yaw)*sin(self.pitch), cos(self.pitch), -cos(self.yaw)*sin(self.pitch)])
            eye = np.cross(right, up)
            basis = np.stack((right, up, eye), axis=1)
            scale = self.zoom*min((self.width()-80)/(s.length+2.8*s.radius), (self.height()-90)/(s.radius*6))
            center = QPointF(self.width()/2, self.height()/2)+self.origin
            origin = np.array([center_z, 0, 0])

            def project(vertices):
                transformed = (np.asarray(vertices)-origin)@basis
                return transformed*np.array([scale, -scale, 1])+np.array([center.x(), center.y(), 0])

            faces = []
            scene = list(self.layers if self.show_analysis else self.neutral)
            if self.show_fixtures:
                scene.extend(self.fixture)
            light = up*.61+eye*.66-right*.39
            light /= np.linalg.norm(light)
            if self.show_fixtures and s.chuck > 0:
                faces.extend(shaded_faces([(jaw, "#90a1ae") for jaw in chuck_jaws(s)], project, eye, light))
            if self.point:
                z, r = self.point
                size = max(s.radius*.17, .045)
                actor = [(face*size+[z, r, 0], color) for face, color in tool_solid(self.tool)]
                faces.extend(shaded_faces(actor, project, eye, light))
            for (vertices, normals), color in scene:
                keep = normals@eye > .015
                if not np.any(keep):
                    continue
                screen = project(vertices[keep])
                n = normals[keep]
                diffuse = np.maximum(0, n@light)
                specular = np.maximum(0, n@(light+eye)/np.linalg.norm(light+eye))**18
                fill = np.maximum(0, n@(-right*.60+up*.4))
                rim = (1-np.maximum(0, n@eye))**2
                brightness = .35+.45*diffuse+.18*fill
                base = QColor(color)
                for quad, intensity, sheen, edge in zip(screen, brightness, specular, rim):
                    rgb = [min(255, int(component*intensity+65*sheen+tint*edge))
                           for component, tint in zip(base.getRgb()[:3], (8, 15, 22))]
                    faces.append((quad[:, 2].mean(), quad, QColor(*rgb)))
            for _, face, color in sorted(faces, key=lambda item: item[0]):
                painter.setPen(QPen(color, .75))
                painter.setBrush(color)
                painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y, _ in face]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            lines = list(self.paths if self.show_paths else ())
            if self.interference:
                lines.append((*self.interference, "#ff825f"))
            for start, end, color in lines:
                projected = project([(*start, 0), (*end, 0)])
                a, b = (QPointF(x, y) for x, y, _ in projected)
                highlighted = color == "#ff825f"
                visible = QPen(QColor(color), 2.4 if highlighted else 1.35)
                visible.setCapStyle(Qt.PenCapStyle.RoundCap)
                if color == "#99afc6":
                    visible.setDashPattern([4, 3])
                painter.setPen(QPen(QColor(14, 29, 44, 172), 4.3 if highlighted else 2.6))
                painter.drawLine(a, b)
                painter.setPen(visible)
                painter.drawLine(a, b)
                distance = (b-a).manhattanLength()
                if highlighted:
                    painter.drawEllipse(b, 8, 8)
                    painter.drawEllipse(b, 3, 3)
                elif distance > 64:
                    v = b-a
                    middle = a+v*.52
                    normal = QPointF(-v.y(), v.x())/distance*5
                    painter.drawLine(middle-v/distance*8+normal, middle)
                    painter.drawLine(middle-v/distance*8-normal, middle)
            if self.dimensions:
                a = QPointF(85, self.height()-63)
                b = QPointF(self.width()-85, self.height()-63)
                dimension(painter, a, b)
                painter.setPen(QColor("#e2eaf1"))
                painter.drawText(self.rect().adjusted(0, 0, 0, -31),
                                 Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                                 f"Ø {s.diameter:g} in    ·    Length {s.length:g} in    ·    Z start {s.start:g} in")
            axis_origin = QPointF(self.width()-55, self.height()-54)
            for vector, label, color in zip(np.eye(3), ("Z", "X", "Y"), ("#89c7ec", "#f2a17d", "#9fd3b1")):
                screen = vector@basis
                tip = axis_origin+QPointF(screen[0], -screen[1])*23
                painter.setPen(QPen(QColor(color), 1.5))
                if (tip-axis_origin).manhattanLength() > 5:
                    painter.drawLine(axis_origin, tip)
                    painter.drawText(tip+QPointF(3, -1), label)
            painter.setPen(QColor("#b1cad9"))
            if self.show_fixtures:
                painter.drawText(16, 43, "Chuck, tailstock and holder: illustrative")

