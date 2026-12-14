"""Machining workspace and offline toolpath display."""
from dataclasses import fields, replace
from math import isfinite

from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform
from cnc_lathe import __version__
from cnc_lathe.machining_icons import export_contact_sheet, install_contact_sheet, supplied_icon
from cnc_lathe.parameter_plate import ParameterDiagram

from cnc_lathe.icons import tool_icon
from cnc_lathe.sheet import ruler_step
from cnc_lathe.turning_view import TurningView
from cnc_lathe.machining_art import PANEL_STYLE, ToolPlate, artwork_projection, control_icon, dimension, draw_solid, tool_solid
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QScrollArea,
    QSlider, QSplitter, QStackedWidget, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from cnc_lathe.machining import (
    DIRECTIONS, OPERATIONS, ORIENTATIONS, TOOL_TYPES, Operation, Tool,
    generate, profile_stamp, stock_bounds, validate_tool,
)


COLORS = {
    "Finished part": "#172e47", "Stock": "#84939e", "Workholding": "#955945",
    "Rapid": "#6b737c", "Approach": "#966025", "Retract": "#98731b",
    "Grooving": "#135a99", "Thread": "#7d368a",
    "Roughing": "#116c87", "Finishing": "#16834e", "Facing": "#7151a0", "Tool": "#bd4c2c",
}
SETUP_FIELDS = (
    ("z_zero", "Axial datum (mapped CAD in)"), ("radius_zero", "Radial datum (mapped CAD in)"),
    ("z_min", "Z travel minimum (in)"), ("z_max", "Z travel maximum (in)"),
    ("x_min", "X travel minimum (physical radius in)"), ("x_max", "X travel maximum (physical radius in)"),
    ("clearance", "Rapid clearance (physical radius in)"), ("confirmed", "Machine dimensions and datum confirmed"),
)
STOCK_FIELDS = (
    ("diameter", "Diameter (in)"), ("length", "Length (in)"), ("start", "Start Z (in)"),
    ("chuck", "Chuck exclusion at low Z (in)"), ("tail", "Tailstock exclusion at high Z (in)"),
)
TOOL_FIELDS = (
    ("name", "Name"), ("number", "Tool number"), ("kind", "Type", TOOL_TYPES),
    ("orientation", "Cutting orientation", ORIENTATIONS), ("nose", "Nose radius (in)"),
    ("insert", "Insert geometry", ("Round nose", "Square grooving", "V threading")),
    ("edge_height", "Active edge height (in)"),
    ("width", "Cutting width (in)"), ("rear_clearance", "Axial clearance envelope (in)"),
    ("z_offset", "Z offset (in)"), ("x_offset", "X offset (physical radius in)"),
    ("feed", "Default cutting feed (in/min)"), ("plunge", "Default plunge feed (in/min)"),
    ("depth", "Default depth (in)"),
)
OP_FIELDS = (
    ("name", "Name"), ("enabled", "Enabled"), ("direction", "Cut direction", DIRECTIONS),
    ("feed", "Cutting feed (in/min)"), ("plunge", "Plunge feed (in/min)"), ("depth", "Depth per pass (in)"),
    ("rough_cleanup", "Follow allowance contour after radial passes"),
    ("allowance", "Finishing allowance, radial (in)"), ("tolerance", "Chord tolerance (in)"),
    ("feed_clearance", "Feed clearance (in)"), ("lead", "Axial clearance lead (in)"),
    ("compensate", "Compensate tool nose"), ("face_z", "Face plane Z (in)"),
    ("face_radius", "Facing stop radius (in)"), ("trace_recesses", "Follow compensated recess contour"),
    ("strict_recess", "Reject modeled recess collisions"),
    ("groove_center", "Groove center Z (in)"), ("groove_width", "Groove width (in)"),
    ("groove_radius", "Groove root radius (in)"),
    ("thread_start", "Thread start Z (in)"), ("thread_end", "Thread end Z (in)"),
    ("thread_pitch", "Pitch (in/rev)"), ("thread_crest", "Crest radius (in)"),
    ("thread_depth", "Thread radial depth (in)"), ("thread_infeed", "Flank infeed angle (°)"),
    ("thread_spring", "Spring passes"), ("thread_rpm", "Preview RPM (0 unspecified)"),
)


OP_HELP = {
    "External roughing": "Radial depth limits each level. Finishing allowance offsets the protected material outward before clipping each cut span.",
    "External finishing": "Nose compensation offsets the cutter center. Follow compensated recess contour may reverse Z around a shoulder. Inspect the insert support and remaining stock in Simulation.",
    "Facing": "Face Z sets the final axial plane. Stop radius limits how far each pass travels toward the spindle axis.",
    "Grooving": "Groove center and width locate the cut along Z. Root radius and depth per pass control stepped plunges. Insert width determines lane spacing.",
    "Threading": "Pitch sets the axial advance per revolution. First depth and flank infeed determine the idealized passes. RPM sets a preview feed only. Spindle synchronization and machine output remain restricted.",
}


def section(layout, title, expanded=True):
    toggle = QToolButton()
    toggle.setObjectName("sectionHeader")
    toggle.setText(title)
    toggle.setCheckable(True)
    toggle.setChecked(expanded)
    toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    toggle.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
    panel = QWidget()
    form = QFormLayout(panel)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
    form.setVerticalSpacing(7)
    panel.setVisible(expanded)

    def expand(checked):
        toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        panel.setVisible(checked)

    toggle.toggled.connect(expand)
    layout.addWidget(toggle)
    layout.addWidget(panel)
    return form


class Inputs:
    def __init__(self, form, value, definitions):
        self.value = value
        self.field_types = {field.name: field.type for field in fields(value)}
        self.widgets = {}
        self.add_fields(form, definitions)

    def add_fields(self, form, fields):
        for name, label, *choices in fields:
            current = getattr(self.value, name)
            if choices:
                widget = QComboBox()
                for item in choices[0]:
                    label_text, data = item if isinstance(item, tuple) else (item, item)
                    widget.addItem(label_text, data)
                if widget.findData(current) < 0:
                    widget.addItem(f"{current} (unavailable)", current)
                widget.setCurrentIndex(widget.findData(current))
            elif isinstance(current, bool):
                widget = QCheckBox()
                widget.setChecked(current)
            else:
                widget = QLineEdit(str(current))
                if isinstance(current, (int, float)):
                    widget.setAlignment(Qt.AlignmentFlag.AlignRight)
                    widget.setMaximumWidth(175)
                    widget.setToolTip(f"{label}. Use a decimal point for fractional values.")
            widget.setObjectName(name)
            widget.setMinimumHeight(25)
            form.addRow(label, widget)
            self.widgets[name] = widget

    def result(self):
        values = {}
        for name, widget in self.widgets.items():
            if isinstance(widget, QComboBox):
                value = widget.currentData()
            elif isinstance(widget, QCheckBox):
                value = widget.isChecked()
            else:
                value = self.field_types[name](widget.text().strip())
                if isinstance(value, float) and not isfinite(value):
                    raise ValueError(f"{name.replace('_', ' ').capitalize()} must be finite.")
            values[name] = value
        return replace(self.value, **values)


def add_buttons(layout, dialog, submit):
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(submit)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)


class PathView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(370, 230)
        self.stock = None
        self.paths = []
        self.drawing_paths = []
        self.only_pass = 0
        self.playhead = None
        self.tool = None
        self.controller_x = "unconfirmed"
        self.true_scale = False
        self.zoom_factor = 1
        self.pan = QPointF()
        self.pan_from = None
        self.camera = None
        self.stock_overlay = ()
        self.highlight = None
        self.active_tool = None
        self.clearance = None
        self.cursor_text = ""
        self.setMouseTracking(True)

    def set_true_scale(self, enabled):
        self.true_scale = enabled
        self.reset_view()

    def reset_view(self):
        self.zoom_factor = 1
        self.pan = QPointF()
        self.update()

    def wheelEvent(self, event):
        self.zoom_factor = min(80, max(.35, self.zoom_factor*(1.2 if event.angleDelta().y() > 0 else 1/1.2)))
        self.update()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.pan_from = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, event):
        self.pan_from = None
        self.unsetCursor()

    def mouseMoveEvent(self, event):
        point = event.position()
        if self.pan_from is not None:
            self.pan += point-self.pan_from
            self.pan_from = point
        if self.camera:
            origin, sx, sy, center_z, center_x = self.camera
            z = center_z+(point.x()-origin.x())/sx
            x = center_x-(point.y()-origin.y())/sy
            self.cursor_text = f"Z {z:.4f} in    Xr {x:.4f} in"
            self.update()

    def draw_section(self, painter, shape, color, pos):
        path = QPainterPath()
        polygons = shape.geoms if hasattr(shape, "geoms") else (shape,)
        for polygon in polygons:
            if polygon.is_empty or polygon.geom_type != "Polygon":
                continue
            for ring in (polygon.exterior, *polygon.interiors):
                points = list(ring.coords)
                path.moveTo(pos(points[0]))
                for point in points[1:]:
                    path.lineTo(pos(point))
                path.closeSubpath()
        painter.fillPath(path, QColor(color))

    def paint_tool(self, painter, tool, anchor, sx, sy):
        if tool is None:
            return
        size = max(7, min(20, tool.width*sx))
        project, eye, light = artwork_projection(QPointF(*anchor), size, .19, .27)
        draw_solid(painter, tool_solid(tool), project, eye, light)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#f9fbfc"))
        painter.setPen(QColor("#b9c9d4"))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if self.stock is None:
            self.paint_tool(painter, self.tool, (self.width()/2, self.height()*.68), 600, 600)
            return
        stock = self.stock
        if stock.length <= 0 or stock.radius <= 0:
            return
        motions = [(path, motion) for path in self.paths for motion in path.motions
                   if not self.only_pass or motion.pass_number == self.only_pass]
        bounds = [path.boundingRect() for path, _ in self.drawing_paths]
        points = [point for _, motion in motions for point in (motion.start, motion.end)]
        min_z = min([stock.start, *(z for z, _ in points), *(b.left() for b in bounds)])
        max_z = max([stock.end, *(z for z, _ in points), *(b.right() for b in bounds)])
        min_x = min([0, *(x for _, x in points), *(b.top() for b in bounds)])
        max_x = max([stock.radius, self.clearance or 0, *(x for _, x in points), *(b.bottom() for b in bounds)])
        area = self.rect().adjusted(54, 32, -30, -42)
        sx = max(1, area.width())/max(.001, (max_z-min_z)*1.08)
        sy = max(1, area.height())/max(.001, (max_x-min_x)*1.15)
        if self.true_scale:
            sx = sy = min(sx, sy)
        sx *= self.zoom_factor
        sy *= self.zoom_factor
        center_z, center_x = (min_z+max_z)/2, (min_x+max_x)/2
        origin = QPointF(area.center())+self.pan
        self.camera = (origin, sx, sy, center_z, center_x)

        def pos(point):
            z, x = point
            return origin+QPointF((z-center_z)*sx, (center_x-x)*sy)

        def rect(low, high, radius):
            return QRectF(pos((low, radius)), pos((high, 0)))

        painter.save()
        painter.setClipRect(area)
        painter.setPen(QPen(QColor(COLORS["Stock"]), 1, Qt.PenStyle.DashLine))
        stock_rect = rect(stock.start, stock.end, stock.radius)
        finish = QLinearGradient(stock_rect.topLeft(), stock_rect.bottomLeft())
        for offset, color in ((0, "#a5bbc9"), (.17, "#e9f2f6"), (.48, "#d2e0e8"), (1, "#a7bbc8")):
            finish.setColorAt(offset, QColor(color))
        painter.setBrush(finish)
        painter.drawRect(stock_rect)
        for shape, color in self.stock_overlay:
            self.draw_section(painter, shape, color, pos)
        painter.setPen(QPen(QColor(COLORS["Workholding"]), 1))
        painter.setBrush(QColor("#f0d7cc"))
        for low, high in stock.fixtures:
            if high > low:
                painter.drawRect(rect(low, high, stock.radius))
        painter.setPen(QPen(QColor(COLORS["Finished part"]), 2))
        from PySide6.QtGui import QPolygonF
        for path in self.paths:
            if path.profile:
                painter.drawPolyline(QPolygonF([pos(p) for p in path.profile]))
        mapping = QTransform().translate(origin.x(), origin.y()).scale(sx, -sy).translate(-center_z, -center_x)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for path, selected in self.drawing_paths:
            painter.setPen(QPen(QColor("#bf4d2f" if selected else "#355873"), 2 if selected else 1.2))
            painter.drawPath(mapping.map(path))
        active = None
        for index, (path, motion) in enumerate(motions):
            if self.playhead is not None and index > self.playhead:
                break
            name = motion.kind
            if name == "Cut":
                name = path.operation if path.operation in ("Facing", "Roughing", "Finishing", "Grooving") else "Finishing"
            style = Qt.PenStyle.DashLine if motion.kind == "Rapid" else Qt.PenStyle.DotLine if motion.kind in ("Approach", "Retract") else Qt.PenStyle.SolidLine
            painter.setPen(QPen(QColor(COLORS[name]), 1.5, style))
            start, end = pos(motion.start), pos(motion.end)
            painter.drawLine(QLineF(start, end))
            if motion.kind in ("Cut", "Thread") and QLineF(start, end).length() > 95:
                dimension(painter, start+(end-start)*.49, start+(end-start)*.55)
            if motion.kind == "Cut" or self.playhead is not None:
                active = path.tool, motion.end
        if self.highlight:
            start, end = map(pos, self.highlight)
            painter.setPen(QPen(QColor("#e55939"), 3))
            painter.drawLine(QLineF(start, end))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(end, 7, 7)
        active = self.active_tool or active
        if active:
            tool, endpoint = active
            point = pos(endpoint)
            self.paint_tool(painter, tool, (point.x(), point.y()), sx, sy)
        painter.restore()
        painter.setPen(QColor("#29475d"))
        from math import ceil, floor
        for horizontal, scale in ((True, sx), (False, sy)):
            from_value = center_z+(area.left()-origin.x())/sx if horizontal else center_x+(origin.y()-area.bottom())/sy
            to_value = center_z+(area.right()-origin.x())/sx if horizontal else center_x+(origin.y()-area.top())/sy
            spacing = ruler_step(scale)
            for tick in range(ceil(from_value/spacing), floor(to_value/spacing)+1):
                value = tick*spacing
                point = pos((value, 0) if horizontal else (0, value))
                if horizontal:
                    painter.drawLine(QLineF(point.x(), area.bottom(), point.x(), area.bottom()+6))
                    painter.drawText(int(point.x())-9, area.bottom()+20, f"{value:g}")
                else:
                    painter.drawLine(QLineF(area.left()-6, point.y(), area.left(), point.y()))
                    painter.drawText(5, int(point.y())+4, f"{value:g}")
        painter.drawText(12, 22, f"X · physical radius (in)     Controller mode · {self.controller_x}")
        painter.drawText(area.left(), self.height()-7, ("True scale" if self.true_scale else "Independent scales")
                         + "     " + self.cursor_text)


class StockDialog(QDialog):
    def __init__(self, stock, parent):
        super().__init__(parent)
        self.setWindowTitle("Stock Setup")
        self.resize(850, 580)
        self.setStyleSheet(PANEL_STYLE)
        layout = QVBoxLayout(self)
        title = QLabel("Cylindrical stock")
        title.setObjectName("machiningTitle")
        layout.addWidget(title)
        self.view = TurningView()
        self.view.dimensions = True
        layout.addWidget(self.view, 1)
        self.inputs = Inputs(section(layout, "Blank and exclusions"), stock, STOCK_FIELDS)
        for field in self.inputs.widgets.values():
            field.textChanged.connect(self.preview)
        self.error = QLabel()
        layout.addWidget(self.error)
        add_buttons(layout, self, self.submit)
        self.preview()

    def preview(self):
        try:
            stock = self.inputs.result()
            stock_bounds(stock)
        except ValueError as error:
            self.error.setText(str(error))
            return
        self.error.clear()
        from shapely.geometry import box

        self.view.set_stock(stock)
        self.view.set_section(box(stock.start, 0, stock.end, stock.radius), None, None, None)

    def submit(self):
        self.preview()
        if not self.error.text():
            self.result_stock = self.view.stock
            self.accept()


class ToolDialog(QDialog):
    def __init__(self, tools, parent):
        super().__init__(parent)
        self.setWindowTitle("Tool Library")
        self.resize(925, 730)
        self.setStyleSheet(PANEL_STYLE)
        self.tools = list(tools)
        layout = QVBoxLayout(self)
        columns = QHBoxLayout()
        layout.addLayout(columns, 1)
        side = QVBoxLayout()
        columns.addLayout(side)
        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.setMaximumWidth(235)
        side.addWidget(self.list)
        for text, callback in (("Add Tool", self.add), ("Delete Tool", self.remove)):
            button = QPushButton(text)
            button.clicked.connect(callback)
            side.addWidget(button)
        self.right = QVBoxLayout()
        columns.addLayout(self.right, 1)
        self.view = ToolPlate()
        self.right.addWidget(self.view)
        self.list.currentRowChanged.connect(self.select)
        self.editor = None
        self.error = QLabel()
        layout.addWidget(self.error)
        add_buttons(layout, self, self.accept)
        self.refresh(0)

    def refresh(self, row):
        self.list.blockSignals(True)
        self.list.clear()
        from PySide6.QtWidgets import QListWidgetItem

        icons = ("External roughing", "Facing", "Grooving", "Threading", "External finishing")
        for tool in self.tools:
            QListWidgetItem(operation_icon(icons[TOOL_TYPES.index(tool.kind)]), f"T{tool.number:02}  {tool.name}", self.list)
        self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        self.select(row)

    def select(self, row):
        if self.editor:
            self.right.removeWidget(self.editor)
            self.editor.deleteLater()
            self.editor = None
        self.error.clear()
        self.view.tool = self.tools[row] if 0 <= row < len(self.tools) else None
        self.view.update()
        if self.view.tool is None:
            return
        self.editor = QScrollArea()
        self.editor.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        self.editor.setWidget(content)
        self.inputs = Inputs(section(layout, "Tool and orientation"), self.view.tool, TOOL_FIELDS[:4])
        self.inputs.add_fields(section(layout, "Insert geometry"), TOOL_FIELDS[4:9])
        self.inputs.add_fields(section(layout, "Offsets and cutting defaults", False), TOOL_FIELDS[9:])
        orientation = self.inputs.widgets["orientation"]
        for i, direction in enumerate(("◀", "▶", "↔")):
            orientation.setItemText(i, f"{direction}   {ORIENTATIONS[i]}")
        for field in self.inputs.widgets.values():
            signal = field.currentIndexChanged if isinstance(field, QComboBox) else field.textChanged
            signal.connect(self.preview)
        apply = QPushButton("Apply Tool Changes")
        apply.setObjectName("primaryMachining")
        apply.clicked.connect(self.apply)
        layout.addWidget(apply)
        layout.addStretch()
        self.right.addWidget(self.editor, 1)

    def preview(self, *_):
        try:
            tool = self.inputs.result()
        except ValueError:
            return
        self.view.tool = tool
        self.view.update()

    def add(self):
        number = max((tool.number for tool in self.tools), default=0)+1
        self.tools.append(Tool(name=f"Tool {number}", number=number))
        self.refresh(len(self.tools)-1)

    def remove(self):
        row = self.list.currentRow()
        if row >= 0:
            self.tools.pop(row)
            self.refresh(min(row, len(self.tools)-1))

    def apply(self):
        row = self.list.currentRow()
        try:
            tool = self.inputs.result()
            validate_tool(tool)
            if any(index != row and other.number == tool.number for index, other in enumerate(self.tools)):
                raise ValueError("Tool numbers must be unique.")
        except ValueError as error:
            self.error.setText(str(error))
            return False
        self.tools[row] = tool
        self.error.clear()
        self.refresh(row)
        return True

    def accept(self):
        if self.editor is None or self.apply():
            super().accept()



def operation_icon(kind):
    artwork = supplied_icon(kind)
    if not artwork.isNull():
        return artwork
    image = QPixmap(64, 64)
    image.setDevicePixelRatio(2)
    image.fill(Qt.GlobalColor.transparent)
    colors = {"External roughing": "#298caf", "External finishing": "#348777",
              "Facing": "#8068ad", "Grooving": "#5277bc", "Threading": "#a15c8b"}
    accents = {"External roughing": [(3, 12), (23, 12), (23, 16), (5, 16), (5, 19), (22, 19)],
               "External finishing": [(3, 13), (10, 13), (14, 18), (23, 18)],
               "Facing": [(22, 10), (22, 22)],
               "Grooving": [(5, 12), (11, 12), (11, 20), (16, 20), (16, 12), (23, 12)],
               "Threading": [(4+i*2.1, 14+4*(i%2)) for i in range(10)]}
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#4f677c"), 1))
        painter.setBrush(QColor("#e4edf3"))
        painter.drawRoundedRect(QRectF(1, 6, 30, 21), 3, 3)
        painter.setBrush(QColor("#b0c5d4"))
        painter.drawRect(QRectF(3, 11, 22, 11))
        painter.drawEllipse(QRectF(22, 11, 6, 11))
        painter.setPen(QPen(QColor(colors[kind]), 1.65))
        painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in accents[kind]]))
        kind_for_tool = {"Facing": "Facing", "Grooving": "Grooving", "Threading": "External threading"}
        tool = Tool(kind=kind_for_tool.get(kind, "External turning"))
        project, eye, light = artwork_projection(QPointF(21, 16), 3.2, .43, .57)
        draw_solid(painter, tool_solid(tool), project, eye, light)
    return QIcon(image)


class MachiningPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setStyleSheet(PANEL_STYLE)
        self.drawing_selection = ()
        self.visible_paths = {}
        self.paths = {}
        self.operation_errors = {}
        self.generation_details = ""
        self.last_signature = None
        self.drawing_signature = None
        self.fit_drawing_on_entry = True
        self.timer = QTimer(self)
        self.timer.setInterval(65)
        self.timer.timeout.connect(self.step)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        layout.addLayout(header)
        self.artwork_controls = {}
        for title, callback in (("Machine Setup…", window.machine_settings), ("Stock Setup…", self.edit_stock),
                                ("Tool Library…", self.edit_tools), ("Generate Toolpaths", self.calculate)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            button.setIcon(control_icon(title))
            self.artwork_controls[title] = button
            button.setIconSize(QSize(21, 21))
            if title == "Generate Toolpaths":
                button.setObjectName("primaryMachining")
            header.addWidget(button)
        header.addStretch()
        import_sheet = QPushButton("Import Icon Sheet…")
        import_sheet.setToolTip("Use the exact glyphs from your machining icon contact sheet.")
        import_sheet.clicked.connect(self.import_sheet)
        header.addWidget(import_sheet)
        self.export_artwork = QPushButton("Save Icon Sheet…")
        self.export_artwork.setEnabled(not supplied_icon("External roughing").isNull())
        self.export_artwork.clicked.connect(self.export_sheet)
        header.addWidget(self.export_artwork)
        self.details = QPushButton("Generation details")
        self.details.setEnabled(False)
        self.details.clicked.connect(lambda: QMessageBox.information(self, "Generation details", self.generation_details))
        header.addWidget(self.details)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setObjectName("statusStrip")
        layout.addWidget(self.notice)
        split = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(split, 1)
        left = QWidget()
        columns = QVBoxLayout(left)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(("Operation sequence", "State"))
        self.tree.setAlternatingRowColors(True)
        self.tree.setIconSize(QSize(21, 21))
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.currentItemChanged.connect(self.rebuild_editor)
        self.tree.itemChanged.connect(self.visibility_changed)
        columns.addWidget(self.tree, 1)
        self.kind = QComboBox()
        for kind in OPERATIONS:
            self.kind.addItem(operation_icon(kind), kind)
        columns.addWidget(self.kind)
        row = QHBoxLayout()
        for text, handler in (("Add", self.add), ("Duplicate", self.duplicate), ("Delete", self.delete),
                              ("Up", lambda: self.reorder(-1)), ("Down", lambda: self.reorder(1))):
            button = QPushButton(text)
            button.clicked.connect(handler)
            row.addWidget(button)
        columns.addLayout(row)
        split.addWidget(left)
        middle = QWidget()
        center = QVBoxLayout(middle)
        self.view = PathView()
        self.rotational = TurningView()
        self.view_stack = QStackedWidget()
        self.view_stack.addWidget(self.view)
        self.view_stack.addWidget(self.rotational)
        center.addWidget(self.view_stack, 1)
        view_tools = QHBoxLayout()
        scale = QCheckBox("True scale")
        scale.toggled.connect(self.view.set_true_scale)
        view_tools.addWidget(scale)
        view_mode = self.view_mode = QComboBox()
        view_mode.addItems(("XZ toolpaths", "Stock and fixtures 3D"))
        view_mode.currentIndexChanged.connect(self.change_view)
        view_tools.addWidget(view_mode)
        fit = QPushButton("Fit view")
        fit.setIcon(control_icon("Fit view"))
        self.artwork_controls["Fit view"] = fit
        fit.clicked.connect(self.fit_view)
        view_tools.addWidget(fit)
        view_tools.addStretch()
        center.addLayout(view_tools)
        legend = QLabel("   ".join(f'<span style="color:{color}">■ {name}</span>' for name, color in COLORS.items()))
        legend.setWordWrap(True)
        center.addWidget(legend)
        playback = QHBoxLayout()
        self.pass_filter = QComboBox()
        self.pass_filter.currentIndexChanged.connect(self.show_paths)
        playback.addWidget(self.pass_filter)
        play = QPushButton("Play / Pause")
        play.clicked.connect(self.play)
        playback.addWidget(play)
        reset = QPushButton("Show Complete")
        reset.clicked.connect(self.reset_playback)
        playback.addWidget(reset)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self.seek)
        playback.addWidget(self.slider, 1)
        center.addLayout(playback)
        split.addWidget(middle)
        self.editor = QScrollArea()
        self.editor.setWidgetResizable(True)
        self.editor.setMinimumWidth(315)
        split.addWidget(self.editor)
        split.setSizes([250, 650, 310])

    @property
    def model(self):
        return self.window.project.machining

    def change(self, config):
        self.window.change_project(replace(self.window.project, machining=config))

    def load_context(self, selection):
        self.drawing_selection = tuple(selection)
        self.refresh()
        if self.fit_drawing_on_entry and self.view.drawing_paths:
            self.change_view(0)
            self.view.reset_view()
            self.fit_drawing_on_entry = False

    def update_drawing_preview(self, project):
        source = (project.lines, project.layers, project.machine, project.machining.setup)
        if source != self.drawing_signature:
            self.drawing_signature = source
            self.fit_drawing_on_entry = True
        setup = project.machining.setup
        machine = project.machine
        axial, radial = machine.axial_sign, machine.radial_sign
        if machine.axial_axis == "unconfirmed":
            mapping = QTransform(1, 0, 0, -1, 0, 0)
        elif machine.axial_axis == "y":
            mapping = QTransform(0, radial, -axial, 0, -setup.z_zero, -setup.radius_zero)
        else:
            mapping = QTransform(axial, 0, 0, -radial, -setup.z_zero, -setup.radius_zero)
        selected = set(self.drawing_selection)
        paths = []
        for index, item in enumerate(self.window.canvas.items):
            if not item.isVisible():
                continue
            if hasattr(item, "path"):
                path = item.path()
            elif hasattr(item, "line"):
                line = item.line()
                path = QPainterPath(line.p1())
                path.lineTo(line.p2())
            else:
                continue
            paths.append((mapping.map(item.sceneTransform().map(path)), index in selected))
        self.view.drawing_paths = paths

    @staticmethod
    def profile_is_stale(project, operation):
        if not operation.profile:
            return False
        try:
            return profile_stamp(project.lines, operation.profile) != operation.profile_stamp
        except ValueError:
            return True

    def row(self):
        return self.tree.indexOfTopLevelItem(self.tree.currentItem())

    def refresh(self, row=None):
        if row is None:
            row = self.row()
        project = self.window.project
        self.update_drawing_preview(project)
        stale = {index for index, op in enumerate(self.model.operations) if self.profile_is_stale(project, op)}
        signature = (project.machine, project.machining, frozenset(stale))
        if signature != self.last_signature:
            self.last_signature = signature
            self.paths.clear()
            self.visible_paths.clear()
            self.operation_errors.clear()
            self.generation_details = ""
            self.details.setEnabled(False)
            if hasattr(self.window, "simulation"):
                self.window.simulation.set_paths(model=self.model, paths={}, x_mode=self.window.project.machine.x_mode)
            self.reset_playback()
        model = self.model
        self.tree.blockSignals(True)
        self.tree.clear()
        for index, operation in enumerate(model.operations):
            warnings = self.paths[index].warnings if index in self.paths else ()
            review = any("Recess accessibility check" in warning for warning in warnings)
            state = ("Disabled" if not operation.enabled else "Blocked" if index in self.operation_errors else
                     "Regenerate" if index in stale else "Review" if review else "Preview" if index in self.paths else "Pending")
            item = QTreeWidgetItem((f"{index+1:02}  {operation.name}", state))
            item.setForeground(1, QColor({"Preview": "#207c5f", "Disabled": "#788694", "Pending": "#8b611e",
                                         "Blocked": "#a43939", "Review": "#8b611e", "Regenerate": "#a43939"}[state]))
            item.setToolTip(0, f"{operation.kind} · T{operation.tool:02}")
            item.setToolTip(1, "Select the updated profile in Drawing, then use Replace Profile and Generate Toolpaths."
                            if index in stale else self.operation_errors.get(index, "\n".join(warnings)))
            item.setIcon(0, operation_icon(operation.kind))
            item.setCheckState(0, Qt.CheckState.Checked if self.visible_paths.get(index, True) else Qt.CheckState.Unchecked)
            self.tree.addTopLevelItem(item)
        self.tree.setCurrentItem(self.tree.topLevelItem(min(row, len(model.operations)-1)) if row >= 0 else None)
        self.tree.blockSignals(False)
        self.view.stock = model.stock
        self.view.controller_x = project.machine.x_mode
        self.notice.setText(
            "Mach3 Turn · X/Z · inches · manual spindle speed and tool changes · offline preview"
            + (" · Machine setup unconfirmed" if not model.setup.confirmed or project.machine.x_mode == "unconfirmed"
               or project.machine.axial_axis == "unconfirmed" else ""))
        if stale:
            self.notice.setText("Drawing profile changed. Select the updated vectors in Drawing, choose Replace Profile, then generate toolpaths again.")
        elif not self.paths:
            guide = ("Select a profile in Drawing, then choose an operation type, click Add, and Generate Toolpaths."
                     if not self.drawing_selection else
                     "Selected drawing vectors are orange. Choose an operation type and click Add or Replace Profile, then Generate Toolpaths.")
            if self.view.drawing_paths and project.machine.axial_axis == "unconfirmed":
                guide += " Drawing shown in XY until the CAD-to-lathe axis mapping is set in Machine Setup."
            self.notice.setText(self.notice.text() + "\n" + guide)
        self.rebuild_editor()
        self.show_paths()

    def rebuild_editor(self, *_):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        row = self.row()
        if row < 0:
            instruction = QLabel("Set up the machine, stock or tools here. For operations that require a profile, select the vector in Drawing, then return and add an operation.")
            instruction.setWordWrap(True)
            layout.addWidget(instruction)
            layout.addStretch()
            self.editor.setWidget(panel)
            return
        operation = self.model.operations[row]
        title = QLabel(operation.kind)
        title.setObjectName("machiningTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(ParameterDiagram(operation))
        button = QPushButton("Apply Operation Settings")
        button.setObjectName("primaryMachining")
        button.clicked.connect(self.apply_operation)
        layout.addWidget(button)
        profile = QLabel(f"Drawing profile · {len(operation.profile)} entities")
        layout.addWidget(profile)
        capture = QPushButton("Replace Profile from Drawing Selection")
        capture.clicked.connect(self.capture_profile)
        layout.addWidget(capture)
        tools = [(f"T{tool.number} · {tool.name}", tool.number) for tool in self.model.tools]
        fields = [("tool", "Tool", tools)]
        for info in OP_FIELDS:
            key = info[0]
            if (key.startswith("face_") and operation.kind != "Facing"
                    or key.startswith("groove_") and operation.kind != "Grooving"
                    or key.startswith("thread_") and operation.kind != "Threading"
                    or key in ("trace_recesses", "strict_recess") and operation.kind != "External finishing"):
                continue
            if key in ("allowance", "rough_cleanup") and operation.kind != OPERATIONS[0]:
                continue
            fields.append(info)
        identity = {"tool", "name", "enabled", "direction"}
        cutting = {"feed", "plunge", "depth", "allowance", "rough_cleanup"}
        clearance = {"tolerance", "feed_clearance", "lead", "compensate", "trace_recesses", "strict_recess"}
        self.inputs = Inputs(section(layout, "Operation and tool"), operation, [f for f in fields if f[0] in identity])
        specific = [f for f in fields if f[0] not in identity | cutting | clearance]
        if specific:
            self.inputs.add_fields(section(layout, "Operation geometry"), specific)
        self.inputs.add_fields(section(layout, "Cutting conditions"), [f for f in fields if f[0] in cutting])
        self.inputs.add_fields(section(layout, "Clearance and accessibility", False), [f for f in fields if f[0] in clearance])
        if operation.kind in OPERATIONS[3:]:
            warning = QLabel("The insert must fit the groove. Width is measured along Z and root is physical radius."
                             if operation.kind == "Grooving" else
                             "Pitch is axial travel per revolution. Preview only until spindle synchronization is verified.")
            warning.setWordWrap(True)
            layout.addWidget(warning)
        help_button = QPushButton("Operation Help")
        help_button.clicked.connect(lambda: QMessageBox.information(self, operation.kind, OP_HELP[operation.kind]))
        layout.addWidget(help_button)
        layout.addStretch()
        self.editor.setWidget(panel)

    def import_sheet(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Machining Icon Sheet", "", "PNG images (*.png)")
        if not path:
            return
        try:
            install_contact_sheet(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot import icon sheet", str(error))
            return
        for label, button in self.artwork_controls.items():
            button.setIcon(control_icon(label))
        for i, operation in enumerate(self.model.operations):
            self.tree.topLevelItem(i).setIcon(0, operation_icon(operation.kind))
        for i, kind in enumerate(OPERATIONS):
            self.kind.setItemIcon(i, operation_icon(kind))
        if hasattr(self.window, "simulation"):
            self.window.simulation.refresh_artwork()
        self.export_artwork.setEnabled(True)
        self.window.statusBar().showMessage("Machining icon sheet imported.", 5000)

    def export_sheet(self):
        filename = f"CNC-Lathe-v{__version__}-Machining-Icons.png"
        path, _ = QFileDialog.getSaveFileName(self, "Save Machining Icon Sheet", filename, "PNG images (*.png)")
        if not path:
            return
        try:
            export_contact_sheet(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Cannot save icon sheet", str(error))

    def edit_stock(self):
        dialog = StockDialog(self.model.stock, self)
        if dialog.exec():
            self.change(replace(self.model, stock=dialog.result_stock))

    def edit_tools(self):
        dialog = ToolDialog(self.model.tools, self)
        if dialog.exec():
            self.change(replace(self.model, tools=tuple(dialog.tools)))

    def edit_operations(self, items, row):
        self.change(replace(self.model, operations=tuple(items)))
        self.refresh(row)

    def add(self):
        kind = self.kind.currentText()
        required = {"Grooving": "Grooving", "Threading": "External threading", "Facing": "Facing"}.get(kind, "External turning")
        tool = next((item for item in self.model.tools if item.kind == required), next(iter(self.model.tools), Tool()))
        op = Operation(kind, kind, tool=tool.number, feed=tool.feed, plunge=tool.plunge, depth=tool.depth,
                       strict_recess=(kind == "External finishing"),
                       face_z=self.model.stock.end-self.model.stock.tail-.25)
        if self.drawing_selection:
            try:
                selection = self.drawing_selection
                op = replace(op, profile=selection, profile_stamp=profile_stamp(self.window.project.lines, selection))
            except ValueError as error:
                QMessageBox.warning(self, "Drawing profile", str(error))
        self.edit_operations((*self.model.operations, op), len(self.model.operations))

    def duplicate(self):
        row = self.row()
        if row >= 0:
            items = list(self.model.operations)
            items.insert(row+1, replace(items[row], name=items[row].name+" copy"))
            self.edit_operations(items, row+1)

    def delete(self):
        row = self.row()
        if row >= 0:
            items = list(self.model.operations)
            items.pop(row)
            self.edit_operations(items, min(row, len(items)-1))

    def reorder(self, delta):
        row = self.row()
        other = row+delta
        if row >= 0 and 0 <= other < len(self.model.operations):
            items = list(self.model.operations)
            items[row], items[other] = items[other], items[row]
            self.edit_operations(items, other)

    def apply_operation(self):
        row = self.row()
        if row < 0:
            return
        try:
            value = self.inputs.result()
            if not value.name.strip():
                raise ValueError("Enter an operation name.")
        except ValueError as error:
            QMessageBox.warning(self, "Operation settings", str(error))
            return
        items = list(self.model.operations)
        items[row] = value
        self.edit_operations(items, row)

    def capture_profile(self):
        row = self.row()
        if row < 0:
            return
        try:
            stamp = profile_stamp(self.window.project.lines, self.drawing_selection)
        except ValueError as error:
            QMessageBox.warning(self, "Drawing profile", str(error))
            return
        items = list(self.model.operations)
        items[row] = replace(items[row], profile=self.drawing_selection, profile_stamp=stamp)
        self.edit_operations(items, row)

    def calculate(self):
        errors = []
        self.operation_errors.clear()
        self.paths.clear()
        self.reset_playback()
        for index, operation in enumerate(self.model.operations):
            if operation.enabled:
                try:
                    self.paths[index] = generate(self.window.project, operation)
                except ValueError as error:
                    self.operation_errors[index] = str(error)
                    errors.append(f"{operation.name} · {error}")
        self.refresh()
        self.window.simulation.set_paths(self.model, self.paths, self.window.project.machine.x_mode)
        messages = []
        if self.paths:
            messages.append(f"{len(self.paths)} operation previews · {sum(len(p.motions) for p in self.paths.values())} motions")
            messages.extend(dict.fromkeys(warning for p in self.paths.values() for warning in p.warnings))
        if errors and self.paths:
            messages.append("Simulation includes generated operations only. Resolve failed operations before evaluating the full sequence.")
        self.generation_details = "\n".join([*messages, *errors])
        self.details.setEnabled(bool(self.generation_details))
        summary = [messages[0]] if messages else []
        for line in [*messages, *errors]:
            if "unconfirmed" in line or "Recess accessibility check" in line or line in errors:
                if line not in summary:
                    summary.append(line)
        self.notice.setText("\n".join(summary[:4]) or "Enable and configure an operation to generate a preview.")

    def visibility_changed(self, item, column):
        if column == 0:
            self.visible_paths[self.tree.indexOfTopLevelItem(item)] = item.checkState(0) == Qt.CheckState.Checked
            self.show_paths()

    def fit_view(self):
        if self.view_stack.currentIndex():
            self.rotational.zoom = 1
            self.rotational.origin = QPointF()
            self.rotational.update()
        else:
            self.view.reset_view()

    def change_view(self, index):
        self.view_mode.setCurrentIndex(index)
        self.view_stack.setCurrentIndex(index)
        self.show_paths()

    def show_paths(self, *_):
        paths = [replace(path, operation=self.model.operations[i].kind.removeprefix("External ").capitalize())
                 for i, path in self.paths.items() if self.visible_paths.get(i, True)]
        self.view.paths = paths
        if self.view_stack.currentIndex():
            from shapely.geometry import box

            stock = self.model.stock
            if stock != self.rotational.stock:
                self.rotational.set_stock(stock)
                self.rotational.set_section(box(stock.start, 0, stock.end, stock.radius), None, None, None)
            self.rotational.show_paths = True
            self.rotational.paths = tuple((m.start, m.end, "#83daf8" if m.kind == "Cut" else "#879cae")
                                          for path in paths for m in path.motions
                                          if self.pass_filter.currentIndex() in (0, m.pass_number, -1))
            self.rotational.update()
        maximum = max((m.pass_number for path in paths for m in path.motions), default=0)
        old = self.pass_filter.currentIndex()
        self.pass_filter.blockSignals(True)
        self.pass_filter.clear()
        self.pass_filter.addItems(["All passes", *(f"Pass {i}" for i in range(1, maximum+1))])
        self.pass_filter.setCurrentIndex(min(max(0, old), maximum))
        self.pass_filter.blockSignals(False)
        self.view.only_pass = self.pass_filter.currentIndex()
        count = sum(not self.view.only_pass or m.pass_number == self.view.only_pass for path in paths for m in path.motions)
        self.slider.setRange(0, max(0, count-1))
        self.view.update()

    def seek(self, value):
        self.view.playhead = value
        self.view.update()

    def play(self):
        if self.timer.isActive():
            self.timer.stop()
        elif self.view.paths:
            if self.view.playhead is None or self.slider.value() >= self.slider.maximum():
                self.slider.setValue(0)
                self.seek(0)
            self.timer.start()

    def step(self):
        if self.slider.value() >= self.slider.maximum():
            self.timer.stop()
        else:
            self.slider.setValue(self.slider.value()+1)

    def reset_playback(self):
        self.timer.stop()
        self.view.playhead = None
        self.view.update()
