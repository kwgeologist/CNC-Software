"""Dimensioned operation illustrations. Drawn geometry is schematic."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from cnc_lathe.machining_art import dimension


# Each profile is an upper axial section. The rest of the section is hatched.
PROFILES = {
    "External roughing": [(23, 71), (65, 71), (65, 84), (142, 84), (165, 100), (250, 100)],
    "External finishing": [(23, 72), (65, 72), (65, 79), (135, 79), (165, 98), (250, 98)],
    "Facing": [(23, 75), (204, 75), (204, 120)],
    "Grooving": [(23, 73), (107, 73), (107, 103), (148, 103), (148, 73), (250, 73)],
    "Threading": [(23, 75), (66, 75), *[(66+i*9, 90 if i % 2 else 75) for i in range(1, 19)], (250, 75)],
}


def annotations(op):
    if op.kind == "External roughing":
        return ((f"Radial depth {op.depth:g} in", (211, 65), (211, 78)),
                (f"Allowance {op.allowance:g} in", (238, 91), (238, 100)))
    if op.kind == "External finishing":
        return ((f"Axial lead {op.lead:g} in", (179, 57), (239, 57)),
                (f"Chord tolerance {op.tolerance:g} in", None, None))
    if op.kind == "Facing":
        return ((f"Face Z {op.face_z:g} in", (204, 113), (250, 113)),
                (f"Stop radius {op.face_radius:g} in", (218, 104), (218, 120)))
    if op.kind == "Grooving":
        return ((f"Axial width {op.groove_width:g} in", (107, 58), (148, 58)),
                (f"Root radius {op.groove_radius:g} in", (127, 103), (127, 120)))
    return ((f"Pitch {op.thread_pitch:g} in/rev", (102, 58), (120, 58)),
            (f"Radial depth {op.thread_depth:g} in", (165, 75), (165, 90)))


class ParameterDiagram(QWidget):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.kind = operation.kind
        self.setMinimumHeight(183)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor("#f3f7fa"))
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#c8d8e3"), 1))
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
            scale = min((self.width()-10)/270, self.height()/177)
            painter.translate((self.width()-270*scale)/2, (self.height()-177*scale)/2)
            painter.scale(scale, scale)
            painter.setPen(QColor("#31536c"))
            painter.setFont(QFont("Sans Serif", 9, QFont.Weight.DemiBold))
            painter.drawText(13, 21, "OPERATION SECTION")
            painter.setFont(QFont("Sans Serif", 8))
            painter.drawText(160, 21, "XZ   /   SCHEMATIC")
            painter.setPen(QPen(QColor("#b3c3ce"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(18, 47, 254, 47)
            painter.drawText(18, 41, "Clearance")
            painter.drawLine(18, 120, 254, 120)
            painter.drawText(220, 133, "Xr = 0")
            contour = PROFILES[self.kind]
            path = QPainterPath(QPointF(*contour[0]))
            for point in contour[1:]:
                path.lineTo(QPointF(*point))
            solid = QPainterPath(path)
            solid.lineTo(contour[-1][0], 120)
            solid.lineTo(contour[0][0], 120)
            solid.closeSubpath()
            painter.fillPath(solid, QColor("#e0eaf0"))
            painter.save()
            painter.setClipPath(solid)
            painter.setPen(QPen(QColor("#b2c7d5"), .65))
            for x in range(-40, 281, 8):
                painter.drawLine(x, 124, x+64, 60)
            painter.restore()
            painter.setPen(QPen(QColor("#254760"), 1.8))
            painter.drawPath(path)
            if self.kind == "External roughing":
                painter.setPen(QPen(QColor("#2b8280"), 1, Qt.PenStyle.DashLine))
                painter.drawLine(175, 65, 250, 65)
                painter.drawLine(175, 78, 250, 78)
                painter.drawLine(175, 91, 250, 91)
            elif self.kind == "External finishing":
                painter.setPen(QPen(QColor("#2b8280"), 1.15, Qt.PenStyle.DashLine))
                painter.drawLine(67, 72, 136, 72)
                painter.drawLine(136, 72, 165, 91)
                painter.drawLine(165, 91, 250, 91)
            elif self.kind == "Facing":
                painter.setPen(QPen(QColor("#2b8280"), 1.1, Qt.PenStyle.DashLine))
                painter.drawLine(209, 67, 209, 104)
                painter.drawLine(204, 104, 224, 104)
            for index, (value, a, b) in enumerate(annotations(self.operation)):
                if a is not None:
                    dimension(painter, QPointF(*a), QPointF(*b))
                painter.setPen(QColor("#26475d"))
                x = 13+132*index
                painter.fillRect(QRectF(x, 146, 123, 21), QColor("#e4edf4"))
                painter.drawText(QRectF(x+5, 146, 117, 21), Qt.AlignmentFlag.AlignVCenter, value)
