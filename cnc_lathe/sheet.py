"""Drawing viewport, datum and scale-aware rulers."""
from math import ceil, floor, log10

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsRectItem,
    QGraphicsScene, QGraphicsView, QGridLayout, QLabel, QStyle, QStyleOptionGraphicsItem, QWidget,
)

from cnc_lathe.job import Job
from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.project import Dimension
from cnc_lathe.geometry import edit_node, editing_nodes, group_bounds
from cnc_lathe.lettering import Lettering, lettering_path
from cnc_lathe.reference_image import ReferenceImage, load_image


def ruler_step(pixels_per_unit):
    target = 75 / pixels_per_unit
    decade = 10 ** floor(log10(target))
    return next(value * decade for value in (1, 2, 5, 10) if value * decade >= target)


class VectorHighlight:
    def paint(self, painter, option, widget=None):
        appearance = QStyleOptionGraphicsItem(option)
        appearance.state &= ~QStyle.StateFlag.State_Selected
        super().paint(painter, appearance, widget)


class DisplayLine(VectorHighlight, QGraphicsLineItem):
    pass


class DisplayPath(VectorHighlight, QGraphicsPathItem):
    pass


class DisplayRectangle(VectorHighlight, QGraphicsRectItem):
    pass


class DisplayImage(VectorHighlight, QGraphicsPixmapItem):
    pass


class Canvas(QGraphicsView):
    coordinates = Signal(float, float)
    clicked = Signal(float, float)
    selection_inspected = Signal()
    viewport_changed = Signal()
    selected = Signal(object)
    context_requested = Signal(object)
    drawing_finished = Signal()
    nudged = Signal(int, int, object, bool)
    handle_moved = Signal(object, object, bool)
    node_moved = Signal(int, int, float, float)

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.job = Job()
        self.items = []
        self.selection_color = QColor("#ff0000")
        self.base_styles = []
        self.preview = []
        self.click_drawing = False
        self.show_axes = True
        self.snap_point = None
        self.geometry = []
        self.edit_nodes = False
        self.drag_node = None
        self.draw_press = None
        self.selection_press = None
        self.drag_handle = None
        self.preview_label = ""
        self.horizontalScrollBar().valueChanged.connect(lambda _: self.viewport_changed.emit())
        self.verticalScrollBar().valueChanged.connect(lambda _: self.viewport_changed.emit())
        self.scene().selectionChanged.connect(self.report_selection)

    def report_selection(self):
        self.selected.emit(sorted(item.data(0) for item in self.scene().selectedItems()))

    def paper(self):
        left, bottom = self.job.sheet
        return QRectF(left, -bottom - self.job.height, self.job.width, self.job.height)

    def vector_item(self, item, pen=None, brush=None):
        if pen is not None:
            item.setPen(pen)
        if brush is not None:
            item.setBrush(brush)
        self.scene().addItem(item)
        return item

    def path_item(self, path, pen, brush=None):
        return self.vector_item(DisplayPath(path), pen, brush)

    def update_selection_appearance(self):
        for item, (original_pen, original_brush, labels) in zip(self.items, self.base_styles):
            selected = item.isSelected()
            if original_pen is not None:
                pen = QPen(original_pen)
                if selected:
                    pen.setColor(self.selection_color)
                if item.pen() != pen:
                    item.setPen(pen)
            if original_brush is not None:
                brush = original_brush
                if selected and brush.style() != Qt.BrushStyle.NoBrush:
                    brush = self.selection_color
                item.setBrush(brush)
            for child, brush in labels:
                child.setBrush(self.selection_color if selected else brush)
        self.viewport().update()

    def add_entity(self, entity, pen):
        if isinstance(entity, Lettering):
            return self.path_item(lettering_path(entity), pen, pen.color())
        if isinstance(entity, ReferenceImage):
            try:
                image = load_image(entity)
            except ValueError:
                x, y, right, top = entity.bounds
                return self.vector_item(DisplayRectangle(QRectF(x, -top, right-x, top-y)), QPen(QColor("#b64b42"), 0))
            item = self.vector_item(DisplayImage(QPixmap.fromImage(image)))
            item.setTransform(QTransform().translate(entity.z1, -entity.x1).rotate(-entity.rotation)
                              .scale(entity.width/image.width(), entity.height/image.height() * (-1 if entity.flipped else 1)))
            item.setOpacity(.8)
            item.setZValue(-1)
            return item
        if isinstance(entity, Dimension) and entity.mode != "linear":
            a, b = QPointF(entity.z1, -entity.x1), QPointF(entity.z2, -entity.x2)
            if entity.mode == "angular":
                from math import cos, radians, sin
                x, y = entity.vertex
                center = QPointF(x, -y)
                radius = abs(entity.offset)
                start, sweep = entity.angles
                rect = QRectF(x-radius, -y-radius, radius*2, radius*2)
                path = QPainterPath(center)
                path.lineTo(a)
                path.moveTo(center)
                path.lineTo(b)
                path.arcMoveTo(rect, start)
                path.arcTo(rect, start, sweep)
                angle = radians(start+sweep/2)
                label_at = QPointF(x+radius*cos(angle), -y-radius*sin(angle))
                text = f"{entity.measurement:.2f}°"
            else:
                start = a if entity.mode == "radius" else 2*a-b
                path = QPainterPath(start)
                path.lineTo(b)
                label_at = (start + b) / 2
                prefix = "R" if entity.mode == "radius" else "Ø"
                text = f"{prefix}{entity.measurement * self.job.display_scale:.3f}"
            item = self.path_item(path, pen)
            label = self.scene().addSimpleText(text)
            label.setBrush(pen.color())
            label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            label.setPos(label_at)
            label.setParentItem(item)
            return item
        if isinstance(entity, Dimension):
            a, b = QPointF(entity.z1, -entity.x1), QPointF(entity.z2, -entity.x2)
            delta = b - a
            normal = QPointF(delta.y(), -delta.x()) / entity.length
            start, end = a + normal * entity.offset, b + normal * entity.offset
            path = QPainterPath(a)
            path.lineTo(start + normal * 0.055)
            path.moveTo(b)
            path.lineTo(end + normal * 0.055)
            path.moveTo(start)
            path.lineTo(end)
            unit = delta / entity.length
            feather = min(0.13, entity.length * 0.08)
            for point, direction in ((start, unit), (end, -unit)):
                path.moveTo(point + direction * feather + normal * (feather * 0.3))
                path.lineTo(point)
                path.lineTo(point + direction * feather - normal * (feather * 0.3))
            item = self.path_item(path, pen)
            label = self.scene().addSimpleText(f"{entity.length * self.job.display_scale:.3f}")
            label.setBrush(pen.color())
            label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            label.setPos((start + end) / 2 + normal * 0.06)
            label.setParentItem(item)
            return item
        if isinstance(entity, Bezier):
            points = [QPointF(x, -y) for x, y in entity.points]
            path = QPainterPath(points[0])
            path.cubicTo(*points[1:])
            return self.path_item(path, pen)
        if isinstance(entity, Curve):
            bounds = QRectF(-entity.major, -entity.minor, entity.major * 2, entity.minor * 2)
            path = QPainterPath()
            path.arcMoveTo(bounds, entity.start)
            path.arcTo(bounds, entity.start, entity.sweep)
            transform = QTransform().translate(entity.z1, -entity.x1).rotate(-entity.rotation)
            return self.path_item(transform.map(path), pen)
        return self.vector_item(DisplayLine(entity.z1, -entity.x1, entity.z2, -entity.x2), pen)

    def refresh(self, lines, job, fit=False, layers=()):
        scene = self.scene()
        self.items = []
        self.base_styles = []
        self.preview = []
        self.geometry = lines
        self.selection_press = None
        self.drag_node = None
        self.drag_handle = None
        with_signals = scene.blockSignals(True)
        scene.clear()
        scene.blockSignals(with_signals)
        self.job = job
        layer_by_name = {layer.name: layer for layer in layers}
        styles = {"Solid": Qt.PenStyle.SolidLine, "Dash": Qt.PenStyle.DashLine, "Dot": Qt.PenStyle.DotLine}
        for index, entity in enumerate(lines):
            layer = layer_by_name.get(entity.layer)
            appearance = entity.appearance
            weight = appearance.weight if appearance.weight is not None else (layer.weight if layer else 0)
            pen = QPen(QColor(appearance.color or (layer.color if layer else None) or job.vector))
            pen.setWidthF(weight * 96 / 2540)
            pen.setCosmetic(True)
            pen.setStyle(styles[appearance.style or (layer.style if layer else "Solid")])
            item = self.add_entity(entity, pen)
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, not layer or not layer.locked)
            item.setVisible(not layer or layer.visible)
            item.setData(0, index)
            self.items.append(item)
            self.base_styles.append((item.pen() if hasattr(item, "pen") else None,
                                     item.brush() if hasattr(item, "brush") else None,
                                     [(child, child.brush()) for child in item.childItems() if hasattr(child, "brush")]))
        box = self.drawing_bounds()
        pad = max(box.width(), box.height()) * 0.45
        scene.setSceneRect(box.adjusted(-pad, -pad, pad, pad))
        self.viewport().update()
        if fit:
            self.fit_drawing()
        self.viewport_changed.emit()

    def show_preview(self, lines):
        for item in self.preview:
            self.scene().removeItem(item)
        self.preview = []
        pen = QPen(QColor("#b07932"), 1.4, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        for line in lines:
            self.preview.append(self.add_entity(line, pen))

    def drawing_bounds(self):
        bounds = self.paper().united(QRectF(-0.1, -0.1, 0.2, 0.2))
        for entity in self.items:
            if entity.isVisible():
                bounds = bounds.united(entity.sceneBoundingRect())
        return bounds

    def fit_drawing(self):
        bounds = self.drawing_bounds()
        margin = max(bounds.width(), bounds.height()) * 0.065
        self.fitInView(bounds.adjusted(-margin, -margin, margin, margin), Qt.AspectRatioMode.KeepAspectRatio)
        self.viewport_changed.emit()

    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor(self.job.workspace))
        paper = self.paper()
        painter.setPen(QPen(QColor("#637585"), 0))
        painter.setBrush(QColor(self.job.paper))
        painter.drawRect(paper)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.job.grid:
            visible = paper.intersected(rect)
            scale = self.job.display_scale
            step = ruler_step(abs(self.transform().m11()) / scale) / scale
            painter.setPen(QPen(QColor("#e0e7ec"), 0))
            for i in range(ceil(visible.left() / step), floor(visible.right() / step) + 1):
                painter.drawLine(QLineF(i * step, visible.top(), i * step, visible.bottom()))
            for i in range(ceil(visible.top() / step), floor(visible.bottom() / step) + 1):
                painter.drawLine(QLineF(visible.left(), i * step, visible.right(), i * step))
        painter.setPen(QPen(QColor("#7692a9"), 0, Qt.PenStyle.DashLine))
        if self.show_axes:
            painter.drawLine(QLineF(rect.left(), 0, rect.right(), 0))
            painter.drawLine(QLineF(0, rect.top(), 0, rect.bottom()))
        size = 3 / abs(self.transform().m11())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillRect(QRectF(-size, -size, 2 * size, 2 * size), QColor("#bc4842"))

    def selection_handles(self):
        items = self.scene().selectedItems()
        if not items:
            return ()
        left, bottom, right, top = group_bounds([self.geometry[item.data(0)] for item in items])
        return (((left+right)/2, (bottom+top)/2), (right, top), (left, bottom))

    def drawForeground(self, painter, rect):
        size = 3 / abs(self.transform().m11())
        painter.setPen(QPen(QColor("#135d93"), 0))
        painter.setBrush(QColor("#d7efff"))
        for selected in self.scene().selectedItems():
            entity = self.geometry[selected.data(0)]
            if isinstance(selected, DisplayImage):
                painter.setPen(QPen(self.selection_color, 0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPolygon(selected.mapToScene(selected.boundingRect()))
                painter.setPen(QPen(QColor("#135d93"), 0))
                painter.setBrush(QColor("#d7efff"))
            points = editing_nodes(entity) if self.edit_nodes or len(self.scene().selectedItems()) == 1 else ()
            if isinstance(entity, Bezier) and self.edit_nodes:
                painter.drawLine(QLineF(entity.z1, -entity.x1, entity.c1x, -entity.c1y))
                painter.drawLine(QLineF(entity.z2, -entity.x2, entity.c2x, -entity.c2y))
            for x, y in points:
                painter.drawRect(QRectF(x - size, -y - size, 2 * size, 2 * size))
        if not self.click_drawing and not self.edit_nodes:
            for x, y in self.selection_handles():
                painter.drawEllipse(QPointF(x, -y), size*1.45, size*1.45)
        if self.preview_label and self.preview:
            anchor = self.mapFromScene(self.preview[-1].sceneBoundingRect().bottomRight())
            painter.save()
            painter.resetTransform()
            painter.setPen(QColor("#81571e"))
            width = painter.fontMetrics().horizontalAdvance(self.preview_label)
            x = min(max(4, anchor.x()+12), max(4, self.viewport().width()-width-8))
            y = min(max(18, anchor.y()+18), self.viewport().height()-4)
            painter.fillRect(QRectF(x-3, y-13, width+6, 17), QColor("#fff9e7"))
            painter.drawText(x, y, self.preview_label)
            painter.restore()
        if self.snap_point is not None:
            x, y = self.snap_point
            painter.setPen(QPen(QColor("#297c55"), 0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(x, -y), 1.6 * size, 1.6 * size)

    def zoom(self, factor):
        scale = self.transform().m11() * factor
        if 0.00001 < scale < 100000:
            self.scale(factor, factor)
            self.viewport().update()
            self.viewport_changed.emit()

    def wheelEvent(self, event):
        if event.angleDelta().y():
            self.zoom(1.2 if event.angleDelta().y() > 0 else 1 / 1.2)
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.viewport_changed.emit()

    def extend_pan_area(self):
        """Keep empty canvas reachable beyond the page and existing vector extents."""
        visible = self.mapToScene(self.viewport().rect()).boundingRect()
        half_width, half_height = visible.width()/2, visible.height()/2
        center = visible.center()
        available = self.sceneRect()
        safety_margin = visible.adjusted(-half_width, -half_height, half_width, half_height)
        if not available.contains(safety_margin):
            area = visible.adjusted(-2*half_width, -2*half_height, 2*half_width, 2*half_height)
            self.scene().setSceneRect(available.united(area))
            self.centerOn(center)

    def mouseMoveEvent(self, event):
        pos = self.mapToScene(event.position().toPoint())
        self.coordinates.emit(pos.x(), -pos.y())
        if self.drag_handle is not None:
            self.handle_moved.emit(self.drag_handle, (pos.x(), -pos.y()), False)
            return
        if self.drag_node is not None:
            index, endpoint = self.drag_node
            old = self.geometry[index]
            try:
                preview = edit_node(old, endpoint, pos.x(), -pos.y())
            except ValueError:
                self.show_preview([])
            else:
                self.show_preview([preview])
            return
        super().mouseMoveEvent(event)
        if self.dragMode() == QGraphicsView.DragMode.ScrollHandDrag and event.buttons() & Qt.MouseButton.LeftButton:
            self.extend_pan_area()

    def boundary_hit(self, screen):
        """Use an eight-pixel pick aperture independent of drawing scale."""
        area = self.mapToScene(screen.x()-8, screen.y()-8,
                               16, 16).boundingRect()
        scene = self.scene()
        hits = scene.items(area, Qt.ItemSelectionMode.IntersectsItemShape)
        eligible = [item for item in hits if item.data(0) is not None and item.isVisible()
                    and item.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable]
        if not eligible:
            return None
        for radius in (1, 3, 5, 8):
            aperture = self.mapToScene(screen.x()-radius, screen.y()-radius,
                                       2*radius, 2*radius).boundingRect()
            items = scene.items(aperture, Qt.ItemSelectionMode.IntersectsItemShape)
            for item in items:
                if item in eligible:
                    return item
        return eligible[0]

    def contextMenuEvent(self, event):
        if event.reason() != event.Reason.Keyboard:
            item = self.boundary_hit(event.pos())
            if item is not None and not item.isSelected():
                self.scene().clearSelection()
                item.setSelected(True)
        self.context_requested.emit(event.globalPos())
        event.accept()

    def mousePressEvent(self, event):
        if self.click_drawing and event.button() == Qt.MouseButton.LeftButton:
            self.draw_press = event.position().toPoint()
            point = self.mapToScene(self.draw_press)
            self.clicked.emit(point.x(), -point.y())
            event.accept()
            return
        if (not self.edit_nodes and self.dragMode() == QGraphicsView.DragMode.RubberBandDrag
                and event.button() == Qt.MouseButton.LeftButton):
            handles = self.selection_handles()
            for index, (x, y) in enumerate(handles):
                if (self.mapFromScene(QPointF(x,-y))-event.position().toPoint()).manhattanLength() <= 8:
                    self.drag_handle = ((x, y), handles[3-index] if index else None)
                    event.accept()
                    return
        if (self.edit_nodes or len(self.scene().selectedItems()) == 1) and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            for item in self.scene().selectedItems():
                index = item.data(0)
                entity = self.geometry[index]
                for endpoint, (x, y) in enumerate(editing_nodes(entity)):
                    if (self.mapFromScene(QPointF(x, -y)) - pos).manhattanLength() <= 10:
                        self.drag_node = (index, endpoint)
                        return
        if (self.dragMode() == QGraphicsView.DragMode.RubberBandDrag
                and event.button() == Qt.MouseButton.LeftButton):
            screen = event.position().toPoint()
            item = self.boundary_hit(screen)
            if item is not None:
                self.selection_press = (screen, item, event.modifiers())
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        direction = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                     Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}.get(event.key())
        if self.click_drawing and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.drawing_finished.emit()
            event.accept()
        elif direction and self.scene().selectedItems() and not self.click_drawing:
            self.nudged.emit(*direction, event.modifiers(), event.isAutoRepeat())
            event.accept()
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.click_drawing and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            self.clicked.emit(pos.x(), -pos.y())
            if self.click_drawing:
                self.drawing_finished.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):
        if self.selection_press is not None and event.button() == Qt.MouseButton.LeftButton:
            start, item, modifiers = self.selection_press
            self.selection_press = None
            if (event.position().toPoint()-start).manhattanLength() < 5:
                scene = self.scene()
                scene.blockSignals(True)
                if modifiers & Qt.KeyboardModifier.ControlModifier:
                    group = self.geometry[item.data(0)].group
                    selected = not item.isSelected()
                    if group:
                        for member in self.items:
                            if self.geometry[member.data(0)].group == group and member.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsSelectable and member.isVisible():
                                member.setSelected(selected)
                    else:
                        item.setSelected(selected)
                else:
                    if not modifiers & Qt.KeyboardModifier.ShiftModifier:
                        scene.clearSelection()
                    item.setSelected(True)
                scene.blockSignals(False)
                self.report_selection()
                self.selection_inspected.emit()
            event.accept()
            return
        if self.draw_press is not None and event.button() == Qt.MouseButton.LeftButton:
            start, self.draw_press = self.draw_press, None
            if self.click_drawing and (event.position().toPoint()-start).manhattanLength() >= 5:
                pos = self.mapToScene(event.position().toPoint())
                self.clicked.emit(pos.x(), -pos.y())
            event.accept()
            return
        if self.drag_handle is not None:
            handle, self.drag_handle = self.drag_handle, None
            pos = self.mapToScene(event.position().toPoint())
            self.handle_moved.emit(handle, (pos.x(), -pos.y()), True)
            return
        if self.drag_node is not None:
            index, endpoint = self.drag_node
            self.drag_node = None
            pos = self.mapToScene(event.position().toPoint())
            self.show_preview([])
            self.node_moved.emit(index, endpoint, pos.x(), -pos.y())
            return
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and self.dragMode() == QGraphicsView.DragMode.RubberBandDrag:
            self.selection_inspected.emit()


class Ruler(QWidget):
    def __init__(self, canvas, vertical=False):
        super().__init__()
        self.canvas = canvas
        self.vertical = vertical
        if vertical:
            self.setFixedWidth(45)
        else:
            self.setFixedHeight(25)
        canvas.viewport_changed.connect(self.update)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), QColor("#eef3f7"))
            painter.setPen(QColor("#60758a"))
            scale = self.canvas.job.display_scale
            per_unit = abs(self.canvas.transform().m11()) / scale
            step = ruler_step(per_unit)
            start = self.canvas.mapToScene(0, 0)
            end = self.canvas.mapToScene(self.width(), self.height())
            lo, hi = (-end.y(), -start.y()) if self.vertical else (start.x(), end.x())
            for tick in range(ceil(lo * scale / step * 5), floor(hi * scale / step * 5) + 1):
                units = tick * step / 5
                is_major = tick % 5 == 0
                if self.vertical:
                    pos = self.canvas.mapFromScene(QPointF(0, -units / scale)).y()
                    painter.drawLine(self.width() - (9 if is_major else 4), pos, self.width(), pos)
                    if is_major:
                        painter.drawText(QRectF(1, pos - 8, self.width() - 11, 16),
                                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{units:g}")
                else:
                    pos = self.canvas.mapFromScene(QPointF(units / scale, 0)).x()
                    painter.drawLine(pos, self.height() - (9 if is_major else 4), pos, self.height())
                    if is_major:
                        painter.drawText(pos + 3, 13, f"{units:g}")


class Sheet(QWidget):
    def __init__(self, canvas):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        self.axes = QLabel("X / Y")
        self.axes.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.axes.setObjectName("rulerCorner")
        grid.addWidget(self.axes, 0, 0)
        grid.addWidget(Ruler(canvas), 0, 1)
        grid.addWidget(Ruler(canvas, vertical=True), 1, 0)
        grid.addWidget(canvas, 1, 1)
