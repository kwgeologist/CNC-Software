"""Original illustrative insert and holder solids for the machining workspaces."""
from math import atan2, cos, pi, sin

import numpy as np
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from cnc_lathe.machining_icons import supplied_icon
from PySide6.QtWidgets import QWidget


BODY = "#567081"
INSERT = "#d9ae63"


def bevel_solid(outline, bottom, top, material):
    """Faceted chamfered solid with a machined rim."""
    xy = np.array(outline, dtype=float)
    center = xy.mean(axis=0)
    rings = [np.column_stack((center+(xy-center)*factor, np.full(len(xy), z)))
             for factor, z in ((.91, bottom), (1, bottom+.08*(top-bottom)),
                               (1, bottom+.82*(top-bottom)), (.88, top))]
    faces = [(rings[0], material), (rings[-1], material)]
    for start, end in zip(rings, rings[1:]):
        faces.extend((np.array((start[i-1], start[i], end[i], end[i-1])), material) for i in range(len(xy)))
    return faces


def circle(center, radius, count=20):
    x, y = center
    return [(x+radius*cos(a), y+radius*sin(a)) for a in np.linspace(0, 2*pi, count, endpoint=False)]


def ring_solid(center, radii, heights, colors):
    """Concentric rim bands with an open center for the fastener recess."""
    bands = [np.array([(x, y, height) for x, y in circle(center, radius, 32)])
             for radius, height in zip(radii, heights)]
    return [(np.array((a[i-1], a[i], b[i], b[i-1])), color)
            for a, b, color in zip(bands, bands[1:], colors) for i in range(len(a))]


def insert_fastener(center):
    seat = ring_solid(center, (.246, .224, .184, .119, .099),
                      (.341, .355, .379, .393, .372),
                      ("#8e692e", "#838f94", "#b8c5cb", "#55646d"))
    recess = np.array([(x, y, .374) for x, y in circle(center, .097, 6)])
    return seat+[(recess, "#233543")]


def tool_solid(tool):
    """Local coordinates have the cutting point at the origin."""
    kind = tool.kind if tool else "External turning"
    orientation = tool.orientation if tool else "Bidirectional"
    if kind == "Grooving":
        insert = [(-.37, 0), (.37, 0), (.37, 1.13), (.25, 1.51), (-.25, 1.51), (-.37, 1.13)]
        pocket, angle, length = (0, .96), 0, 4.4
    elif kind == "External threading":
        insert = [(0, 0), (.67, 1.14), (.42, 1.76), (-.42, 1.76), (-.67, 1.14)]
        pocket, angle, length = (0, 1.22), 0, 4.5
    elif kind == "Facing":
        insert = [(0, 0), (.87, .42), (.97, 1.47), (.13, 1.08)]
        pocket, angle, length = (.48, .77), .50, 4.3
    elif kind == "Custom":
        insert = circle((0, .68), .68)
        pocket, angle, length = (0, .68), .27, 4.3
    else:
        insert = [(0, 0), (.91, .63), (.77, 1.76), (-.31, 1.09)]
        pocket, angle, length = (.33, 1.02), -.27, 4.4
    tip_width = .33 if kind == "Grooving" else .64
    shank = [(-tip_width, .65), (.55, .75), (.79, 1.52), (.86, length),
             (-.81, length), (-.82, 2.03)]
    shank = [(x+sin(angle)*y, y) for x, y in shank]
    faces = bevel_solid(shank, -.47, .03, BODY)
    grip = [(-.70+sin(angle)*length, length-.72), (.67+sin(angle)*length, length-.72),
            (.67+sin(angle)*length, length-.19), (-.70+sin(angle)*length, length-.19)]
    faces += bevel_solid(grip, .035, .058, "#7a8e9a")
    if tool:
        width = min(1.65, max(.55, tool.width/.125))
        insert = [(x*width, y) for x, y in insert]
        pocket = (pocket[0]*width, pocket[1])
        if kind not in ("Custom", "Grooving"):
            tip = np.array(insert[0])
            blend = min(.22, max(.018, tool.nose/max(tool.width, .001)*.52))
            a, b = np.array(insert[-1]), np.array(insert[1])
            insert = [tip+(a-tip)*blend, tip+(b-tip)*blend, *insert[1:]]
    faces += bevel_solid(insert, -.12, .34, INSERT)
    cover = np.array(insert)
    middle = cover.mean(axis=0)
    rims = [np.column_stack((middle+(cover-middle)*factor, np.full(len(cover), height)))
            for factor, height in ((.874, .341), (.79, .343), (.61, .345))]
    for a, b, material in zip(rims, rims[1:], ("#e3be70", "#a97735")):
        faces.extend((np.array((a[i-1], a[i], b[i], b[i-1])), material) for i in range(len(a)))
    faces += insert_fastener(pocket)
    sign = -1 if orientation == "Toward +Z" else 1
    return [(face*np.array([sign, 1, 1]), color) for face, color in faces]


def shaded_faces(faces, project, eye, light):
    projected = []
    for vertices, material in faces:
        vertices = np.asarray(vertices)
        normal = np.cross(vertices[1]-vertices[0], vertices[-1]-vertices[0])
        norm = np.linalg.norm(normal)
        if norm < 1e-10:
            continue
        normal /= norm
        if normal@eye < 0:
            normal = -normal
        lambert = max(0, normal@light)
        half = (light+eye)/np.linalg.norm(light+eye)
        highlight = max(0, normal@half)**28
        rim = (1-max(0, normal@eye))**2
        color = QColor(material)
        rgb = [min(255, int(channel*(.41+.52*lambert)+65*highlight+tint*rim))
               for channel, tint in zip(color.getRgb()[:3], (6, 13, 21))]
        screen = project(vertices)
        projected.append((screen[:, 2].mean(), screen, QColor(*rgb)))
    return projected


def draw_solid(painter, faces, project, eye, light, *, outlines=False):
    for _, screen, color in sorted(shaded_faces(faces, project, eye, light), key=lambda face: face[0]):
        painter.setBrush(color)
        painter.setPen(QPen(color.darker(132) if outlines else color, .65))
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y, _ in screen]))


def artwork_projection(origin, scale, yaw=.38, tilt=.52):
    right = np.array([cos(yaw), 0, -sin(yaw)])
    up = np.array([-sin(yaw)*sin(tilt), cos(tilt), -cos(yaw)*sin(tilt)])
    eye = np.cross(right, up)
    basis = np.stack((right, up, eye), axis=1)
    light = (up*.57+eye*.76-right*.32)
    light /= np.linalg.norm(light)

    def project(vertices):
        return (vertices@basis)*[scale, -scale, 1]+[origin.x(), origin.y(), 0]

    return project, eye, light


def dimension(painter, a, b):
    painter.setPen(QPen(QColor("#547795"), 1))
    painter.drawLine(QLineF(a, b))
    angle = atan2(b.y()-a.y(), b.x()-a.x())
    for point, direction in ((a, angle), (b, angle+pi)):
        for offset in (-.48, .48):
            painter.drawLine(QLineF(point, point+QPointF(6*cos(direction+offset), 6*sin(direction+offset))))


class ToolPlate(QWidget):
    def __init__(self):
        super().__init__()
        self.tool = None
        self.setMinimumHeight(225)

    def paintEvent(self, event):
        tool = self.tool
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor("#edf3f7"))
            painter.setPen(QColor("#91a8ba"))
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
            if tool is None:
                return
            painter.setPen(QColor("#26475e"))
            painter.drawText(14, 24, f"T{tool.number:02}  /  {tool.kind}")
            painter.setPen(QColor("#5c788c"))
            painter.drawText(self.width()-180, 24, "INSERT AND HOLDER")
            origin = QPointF(self.width()*.46, self.height()-47)
            scale = min(39, self.height()/6.2)
            project, eye, light = artwork_projection(origin, scale)
            draw_solid(painter, tool_solid(tool), project, eye, light, outlines=True)
            painter.setPen(QPen(QColor("#688da6"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QLineF(19, origin.y(), self.width()-20, origin.y()))
            painter.drawLine(QLineF(origin.x(), origin.y()+17, origin.x(), origin.y()-31))
            dimension(painter, origin+QPointF(-37, 13), origin+QPointF(37, 13))
            painter.setPen(QColor("#26475e"))
            painter.drawText(int(origin.x())-59, self.height()-8, f"Insert width {tool.width:g} in")
            painter.drawText(15, 54, f"Nose radius   R {tool.nose:g} in")
            painter.drawText(15, 76, f"Edge height   {tool.edge_height:g} in")
            painter.drawText(int(self.width()*.64), 61, f"Z offset   {tool.z_offset:+g} in")
            painter.drawText(int(self.width()*.64), 82, f"Xr offset   {tool.x_offset:+g} in")
            painter.setPen(QPen(QColor("#7190a5"), 1))
            shoulder = QPointF(115, 111)
            tip = origin+QPointF(-4, -3)
            painter.drawLine(QPointF(15, 111), shoulder)
            painter.drawLine(shoulder, tip)
            painter.drawEllipse(tip, 2, 2)
            painter.setPen(QColor("#26475e"))
            painter.drawText(15, 106, "Cutting edge")
            if tool.kind == "External threading":
                painter.drawText(15, 93, "60° illustrative profile")
            painter.drawText(int(self.width()*.64), 104, tool.orientation)


PANEL_STYLE = """
QToolButton#sectionHeader { background: #e4edf4; border: 1px solid #b8cbd9; color: #26475e;
    font-weight: 600; padding: 6px; text-align: left; }
QLabel#machiningTitle { color: #213c52; font-size: 23px; font-weight: 600; }
QLabel#panelTitle { color: #294b66; font-size: 14px; font-weight: 600; padding: 6px 0; }
QLabel#findingSummary { color: #35566e; background: #eaf1f6; border-radius: 3px; padding: 7px; }
QListWidget#motionFindings { border: 1px solid #bfceda; background: #f7fafc; alternate-background-color: #edf3f7; }
QListWidget#motionFindings::item { padding: 6px 7px; border-bottom: 1px solid #dce5eb; }
QLineEdit, QComboBox { padding: 2px 5px; }
QToolButton#sectionHeader:checked { border-left: 3px solid #4284af; }
QLabel#statusStrip { background: #edf4f8; border: 1px solid #c9d8e3; padding: 7px 9px; color: #25475e; }
QTreeWidget::item:selected, QListWidget::item:selected { background: #bfd9ee; color: #172f45; }
QPushButton#primaryMachining { background: #28618a; color: white; border: 1px solid #1f4e70; padding: 6px 10px; }
QPushButton#primaryMachining:hover { background: #33739f; }
"""


def control_icon(action):
    """Draw a compact full-color operation/viewport control glyph."""
    artwork = supplied_icon(action)
    if not artwork.isNull():
        return artwork
    image = QPixmap(48, 48)
    image.setDevicePixelRatio(2)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#2f5370"), 1.25))
        painter.setBrush(QColor("#73afcb"))
        if action in ("Play", "Generate Toolpaths", "Step"):
            painter.setBrush(QColor("#62ac83") if action != "Step" else QColor("#79adce"))
            painter.drawPolygon(QPolygonF([QPointF(6, 4), QPointF(18, 12), QPointF(6, 20)]))
            if action == "Step":
                painter.drawLine(QLineF(19, 4, 19, 20))
        elif action == "Pause":
            for x in (6, 14):
                painter.drawRoundedRect(QRectF(x, 5, 4, 14), 1, 1)
        elif action == "Fit view":
            for x, y, dx, dy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1)):
                painter.drawPolyline(QPolygonF([QPointF(x, y+5*dy), QPointF(x, y), QPointF(x+5*dx, y)]))
        elif action == "Machine Setup…":
            painter.setBrush(QColor("#a8becd"))
            painter.drawRoundedRect(QRectF(3, 6, 18, 12), 2, 2)
            painter.drawLine(QLineF(3, 21, 21, 21))
            painter.setBrush(QColor("#dcb36a"))
            painter.drawEllipse(QRectF(6, 9, 6, 6))
            painter.drawLine(QLineF(14, 12, 19, 12))
        elif action == "Stock Setup…":
            painter.setBrush(QColor("#99c0d4"))
            painter.drawRoundedRect(QRectF(3, 6, 16, 12), 5, 5)
            painter.setBrush(QColor("#6d96ae"))
            painter.drawEllipse(QRectF(13, 6, 8, 12))
            painter.drawLine(QLineF(4, 21, 20, 21))
            painter.drawLine(QLineF(4, 18, 4, 22))
            painter.drawLine(QLineF(20, 18, 20, 22))
        elif action == "Tool Library…":
            project, eye, light = artwork_projection(QPointF(11, 20), 3.6)
            draw_solid(painter, tool_solid(None), project, eye, light, outlines=True)
        elif action == "Restart":
            painter.drawArc(QRectF(5, 5, 15, 15), 0, 290*16)
            painter.drawPolygon(QPolygonF([QPointF(3, 5), QPointF(4, 12), QPointF(10, 9)]))
        else:
            painter.setBrush(QColor("#76a9c3"))
            painter.drawRect(QRectF(6, 7, 12, 10))
            painter.drawEllipse(QRectF(14, 7, 6, 10))
            painter.setBrush(QColor("#e3bc74"))
            painter.drawEllipse(QRectF(3, 7, 6, 10))
    return QIcon(image)
