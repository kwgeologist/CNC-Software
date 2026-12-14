"""Scalable desktop icons and original CAD symbols."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


@lru_cache(maxsize=100)
def tool_icon(name):
    icon = QIcon()
    art = Path(__file__).with_name("art")
    asset = next((art / source / f"{name}.svg" for source in ("original", "freecad")
                  if (art / source / f"{name}.svg").is_file()), None)
    renderer = None
    if asset is not None:
        renderer = QSvgRenderer(str(asset))
    else:
        asset = art / "tabler" / f"{name}.svg"
        if asset.is_file():
            svg = asset.read_bytes().replace(b'currentColor', b'#244359')
            renderer = QSvgRenderer(svg)
    for density in (1, 2, 3):
        image = QPixmap(24 * density, 24 * density)
        image.setDevicePixelRatio(density)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if renderer is not None and renderer.isValid():
                renderer.render(p, QRectF(0, 0, 24, 24))
                icon.addPixmap(image.copy())
                continue
            pen = QPen(QColor("#284766"), 1.35)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)

            def path(*points, fill=None):
                polygon = QPolygonF([QPointF(*point) for point in points])
                if fill:
                    p.setBrush(QColor(fill))
                    p.drawPolygon(polygon)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                else:
                    p.drawPolyline(polygon)

            def box(x, y, w, h, color="#a9cee1"):
                p.setBrush(QColor(color))
                p.drawRect(QRectF(x, y, w, h))
                p.setBrush(Qt.BrushStyle.NoBrush)

            def dot(x, y):
                p.setBrush(QColor("#f3f8fb"))
                p.drawEllipse(QPointF(x, y), 1.8, 1.8)
                p.setBrush(Qt.BrushStyle.NoBrush)

            match name:
                case "new":
                    path((5, 2), (14, 2), (19, 7), (19, 21), (5, 21), fill="#edf8fc")
                    path((14, 2), (14, 7), (19, 7))
                case "open":
                    path((2, 7), (3, 5), (10, 5), (12, 7), (21, 7), (21, 19), (2, 19), fill="#ecc989")
                    path((2, 19), (6, 10), (23, 10), (20, 19), fill="#f7dc9c")
                case "save":
                    box(3, 3, 18, 18, "#78b0cf")
                    box(7, 3, 10, 6, "#f2f7fa")
                    box(7, 14, 10, 7, "#f2f7fa")
                case "line" | "polyline":
                    points = [(4, 19), (19, 5)] if name == "line" else [(4, 19), (9, 8), (14, 14), (20, 5)]
                    path(*points)
                    for x, y in points:
                        dot(x, y)
                case "rectangle" | "grid" | "fit":
                    box(4, 5, 16, 14, "#d6eaf4")
                    if name == "grid":
                        for coord in (9, 15):
                            path((coord, 5), (coord, 19))
                            path((4, coord), (20, coord))
                    elif name == "fit":
                        path((8, 12), (16, 12))
                        path((12, 8), (12, 16))
                case "circle" | "ellipse" | "zoom":
                    p.setBrush(QColor("#c7e2f1"))
                    p.drawEllipse(QRectF(4, 4 if name != "ellipse" else 7, 14, 14 if name != "ellipse" else 10))
                    if name == "zoom":
                        path((16, 16), (22, 22))
                case "delete":
                    box(7, 7, 10, 13, "#efc9c4")
                    path((5, 7), (19, 7))
                    path((9, 5), (9, 3), (15, 3), (15, 5))
                case "cut":
                    p.drawEllipse(QRectF(4, 13, 6, 6))
                    p.drawEllipse(QRectF(13, 13, 6, 6))
                    path((9, 14), (19, 4))
                    path((14, 14), (4, 4))
                case "copy" | "paste":
                    box(3, 4, 12, 13, "#c0d9e7")
                    box(8, 8, 12, 13, "#eef7fa")
                    if name == "paste":
                        box(11, 6, 6, 4, "#e8c185")
                case "undo" | "redo" | "rotate":
                    if name == "redo":
                        p.translate(24, 0)
                        p.scale(-1, 1)
                    p.drawArc(QRectF(5, 6, 15, 13), -100 * 16, 250 * 16)
                    path((4, 6), (4, 12), (10, 12))
                case "select":
                    path((5, 3), (5, 20), (10, 15), (14, 21), (16, 19), (12, 13), (20, 13), fill="#f0f6fa")
                case "move" | "pan":
                    path((3, 12), (21, 12))
                    path((12, 3), (12, 21))
                    path((9, 6), (12, 3), (15, 6))
                    path((9, 18), (12, 21), (15, 18))
                    path((6, 9), (3, 12), (6, 15))
                    path((18, 9), (21, 12), (18, 15))
                case "mirror":
                    path((10, 5), (3, 17), (10, 17), fill="#a9cee1")
                    path((14, 5), (21, 17), (14, 17), fill="#e6bc74")
                case "align":
                    path((4, 3), (4, 21))
                    box(6, 5, 12, 5)
                    box(6, 14, 7, 5)
                case "offset":
                    box(3, 3, 18, 18, "#f4dcd7")
                    box(7, 7, 10, 10, "#a9cee1")
                case "logo":
                    path((3, 2), (21, 2), (23, 5), (23, 19), (20, 22), (3, 22), (1, 19), (1, 5),
                         fill="#254760")
                    p.setPen(QPen(QColor("#d9eef8"), 1.4))
                    path((5, 7), (9, 7), (13, 10), (19, 10), (19, 15), (13, 15), (9, 18), (5, 18))
                    p.setPen(QPen(QColor("#f2c47c"), 1.4))
                    path((4, 12), (21, 12))
                case "setup":
                    path((3, 14), (8, 7), (21, 8), (17, 15), fill="#b9d5e7")
                    path((3, 14), (17, 15), (17, 18), (3, 17), fill="#718da3")
                    path((17, 15), (21, 8), (21, 11), (17, 18), fill="#92a8b8")
                    path((4, 21), (17, 21))
                    path((20, 16), (23, 12))
                case "arc" | "ellipse_arc" | "fillet":
                    p.drawArc(QRectF(4, 5, 16, 16 if name != "ellipse_arc" else 10), 12 * 16, 158 * 16)
                    dot(4, 11)
                    dot(20, 11)
                case "point":
                    path((3, 12), (21, 12))
                    path((12, 3), (12, 21))
                    dot(12, 12)
                case "construction" | "centerline":
                    p.setPen(QPen(QColor("#284766"), 1.3, Qt.PenStyle.DashDotLine))
                    path((3, 19 if name == "construction" else 12), (21, 5 if name == "construction" else 12))
                case "dimension":
                    path((3, 18), (3, 5))
                    path((21, 18), (21, 5))
                    path((3, 10), (21, 10))
                    path((7, 8), (3, 10), (7, 12))
                    path((17, 8), (21, 10), (17, 12))
                case "stretch" | "nodes":
                    path((4, 18), (8, 6), (16, 9), (20, 18), fill="#d5e7ef")
                    dot(4, 18)
                    dot(8, 6)
                    dot(16, 9)
                    dot(20, 18)
                case "trim" | "extend" | "break" | "join":
                    path((4, 18), (11, 11))
                    path((14, 8), (20, 2))
                    if name == "trim":
                        path((7, 5), (18, 16))
                    elif name == "extend":
                        path((16, 3), (20, 2), (19, 7))
                    else:
                        dot(11, 11)
                        dot(14, 8)
                case "chamfer":
                    path((5, 19), (5, 10), (12, 4), (21, 4))
                case "align_right" | "align_top" | "align_bottom":
                    p.translate(12, 12)
                    p.rotate({"align_right": 180, "align_top": 90, "align_bottom": -90}[name])
                    p.translate(-12, -12)
                    path((4, 3), (4, 21))
                    box(6, 5, 12, 5)
                    box(6, 14, 7, 5)
                case "array" | "nest" | "distribute":
                    for x, y in [(3, 3), (13, 3), (3, 13), (13, 13)]:
                        box(x, y, 7 if name != "nest" or y == 3 else 5, 7)
                case "polygon" | "star":
                    from math import cos, pi, sin
                    count = 6 if name == "polygon" else 10
                    points = []
                    for i in range(count):
                        angle = i * 2 * pi / count - pi / 2
                        radius = 9 if name == "polygon" or i % 2 == 0 else 4.3
                        points.append((12 + radius * cos(angle), 12 + radius * sin(angle)))
                    path(*points, fill="#bad6e7" if name == "polygon" else "#e9c585")
                case "spline" | "fit_curves" | "join_curve" | "fit_text":
                    from PySide6.QtGui import QPainterPath
                    if name == "fit_curves":
                        p.setPen(QPen(QColor("#a67550"), 1, Qt.PenStyle.DashLine))
                        path((3, 17), (8, 7), (13, 10), (20, 5))
                    p.setPen(QPen(QColor("#2b617b"), 1.55))
                    curve = QPainterPath(QPointF(3, 17))
                    curve.cubicTo(5, 1, 16, 17, 21, 5)
                    p.drawPath(curve)
                    dot(3, 17)
                    dot(21, 5)
                    if name == "spline":
                        path((3, 17), (5, 4))
                        dot(5, 4)
                    if name == "fit_text":
                        p.drawText(QRectF(6, 8, 13, 12), Qt.AlignmentFlag.AlignCenter, "A")
                case "bitmap" | "trace" | "crop":
                    box(3, 4, 18, 15, "#d6e6ed")
                    p.setBrush(QColor("#e5b361"))
                    p.drawEllipse(QPointF(16, 8), 2, 2)
                    path((4, 17), (9, 10), (13, 14), (17, 11), (20, 17), fill="#92b9a5")
                    if name == "trace":
                        path((6, 19), (10, 12), (15, 15))
                        dot(10, 12)
                    elif name == "crop":
                        path((6, 2), (6, 16), (23, 16))
                        path((1, 7), (17, 7), (17, 21))
                case "text" | "boxed_text" | "space_text" | "vector_text":
                    if name == "boxed_text":
                        box(3, 4, 18, 15, "#dbe8f0")
                    p.setPen(QPen(QColor("#344b70"), 1.65))
                    path((6, 17), (11, 6), (16, 17))
                    path((8, 13), (14, 13))
                    if name == "vector_text":
                        dot(11, 6)
                        dot(6, 17)
                    elif name == "space_text":
                        path((3, 20), (21, 20))
                        path((3, 20), (5, 18))
                        path((21, 20), (19, 18))
                    elif name == "text":
                        path((18, 7), (21, 7), (21, 17))
                case "weld" | "subtract" | "intersect" | "trim_boundary":
                    p.setPen(QPen(QColor("#325064"), 1.2))
                    if name == "weld":
                        path((3, 5), (14, 5), (14, 9), (21, 9), (21, 19), (9, 19), (9, 15), (3, 15),
                             fill="#8fc5ac")
                    else:
                        box(3, 5, 11, 10, "#d5e5f0")
                        box(9, 9, 12, 10, "#eaf0f4")
                        if name == "intersect":
                            box(9, 9, 5, 6, "#75b59c")
                        elif name == "subtract":
                            path((3, 5), (14, 5), (14, 9), (9, 9), (9, 15), (3, 15), fill="#e0a595")
                        else:
                            path((12, 5), (12, 20))
                            path((4, 18), (12, 13))
                case "group" | "ungroup":
                    box(5, 5, 7, 7, "#caaddf")
                    box(11, 11, 7, 7, "#a6c9e0")
                    p.setPen(QPen(QColor("#406081"), 1, Qt.PenStyle.DashLine))
                    if name == "group":
                        p.drawRect(QRectF(2, 2, 19, 19))
                    else:
                        p.drawRect(QRectF(2, 2, 10, 10))
                        p.drawRect(QRectF(12, 12, 10, 10))
                case "center_job" | "center_job_x" | "center_job_y" | "align_centers" | "align_x" | "align_y":
                    if name.startswith("center_job"):
                        box(3, 4, 18, 16, "#f4f8fb")
                        box(9, 9, 6, 6, "#d5aa72")
                    else:
                        box(4, 6, 11, 6, "#9abed6")
                        box(10, 13, 10, 5, "#a8c9b4")
                    p.setPen(QPen(QColor("#465e91"), 1.15, Qt.PenStyle.DashLine))
                    if name in ("center_job", "center_job_x", "align_centers", "align_x"):
                        path((12, 3), (12, 21))
                    if name in ("center_job", "center_job_y", "align_centers", "align_y"):
                        path((2, 12), (22, 12))
                case "distribute_y" | "polar_array" | "path_array":
                    if name == "distribute_y":
                        for y in (3, 10, 17):
                            box(7 if y != 10 else 9, y, 10 if y != 10 else 6, 4)
                        path((4, 3), (4, 21))
                    elif name == "polar_array":
                        p.drawEllipse(QRectF(5, 5, 14, 14))
                        for x, y in ((10, 3), (17, 10), (10, 17), (3, 10)):
                            box(x, y, 4, 4, "#a9cdb6")
                    else:
                        path((3, 19), (9, 10), (19, 5))
                        for x, y in ((3, 16), (9, 7), (17, 3)):
                            box(x, y, 5, 5, "#c5afde")
                case "texture" | "plates":
                    box(3, 4, 18, 16, "#d8e5ec")
                    if name == "texture":
                        for i in (6, 10, 14):
                            path((5, i + 3), (9, i), (13, i + 2), (19, i))
                    else:
                        for x, y in ((5, 6), (13, 6), (5, 13), (13, 13)):
                            box(x, y, 6, 5, "#e4c58b")
                case "measure" | "properties" | "validate" | "boundary":
                    if name == "measure":
                        path((3, 17), (16, 5), (21, 10), (8, 22), fill="#efcf91")
                        for i in (0, 3, 6):
                            path((8+i, 13-i), (10+i, 15-i))
                    elif name == "properties":
                        box(5, 3, 14, 18, "#e4eef4")
                        for y in (7, 11, 15):
                            path((8, y), (16, y))
                    elif name == "validate":
                        box(4, 4, 15, 15, "#ddede7")
                        p.setPen(QPen(QColor("#417957"), 1.7))
                        path((7, 12), (10, 15), (17, 7))
                    else:
                        box(3, 3, 18, 18, "#f3f8fb")
                        path((6, 16), (10, 7), (17, 10), fill="#b2cfe1")
                case "distort" | "interactive" | "alignment" | "join_straight" | "join_move" | "scale":
                    if name.startswith("join"):
                        path((3, 17), (9, 11), (15, 11), (21, 5))
                        dot(9, 11)
                        dot(15, 11)
                        if name == "join_move":
                            path((7, 7), (10, 7), (10, 4))
                            path((17, 7), (14, 7), (14, 4))
                    elif name == "alignment":
                        path((4, 3), (4, 21))
                        box(7, 5, 12, 5)
                        box(7, 14, 8, 5, "#a8c9b4")
                    else:
                        path((5, 7), (17, 4), (20, 17), (4, 20), fill="#c8dfed")
                        dot(5, 7)
                        dot(20, 17)
                        if name == "scale":
                            path((13, 10), (21, 2), (17, 2))
                case "import":
                    box(4, 4, 15, 15, "#d4e8f3")
                    path((3, 20), (14, 9), (9, 9))
                    path((14, 9), (14, 14))
                case "getting_started" | "manual" | "tutorial" | "about":
                    box(4, 4, 16, 16, "#d3e5ee")
                    p.setPen(QPen(QColor("#316384"), 1.5))
                    path((8, 8), (16, 8))
                    path((8, 12), (16, 12))
                    path((8, 16), (13, 16))
                case _:
                    path((3, 12), (21, 12))
                    dot(8, 12)
                    dot(16, 12)
        icon.addPixmap(image)
    return icon
