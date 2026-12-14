"""Dockable drawing tools and precision entry."""
from math import atan2, degrees, hypot

from PySide6.QtCore import QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QFontDatabase

from cnc_lathe.geometry import bounds
from PySide6.QtWidgets import (
    QMenu,
    QCheckBox, QComboBox, QDockWidget, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLayout, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget,
)

from cnc_lathe.icons import tool_icon
from cnc_lathe.lettering import Lettering, font_available, installed_font_families, make_lettering_font
from cnc_lathe.project import Dimension, Line
from cnc_lathe.curves import Bezier, Curve, arc_through
from cnc_lathe.geometry import extend_line, move, offset_entities, outline, path_copies, rectangle_outline, rotate, scale, segments, shear, vector_texture

from cnc_lathe.toolbar_inventory import TOOL_GROUPS

GRAPHICAL = {
    "line": 2, "polyline": 2, "rectangle": 2, "rectangle_size": 2, "square": 2,
    "circle": 2, "ellipse": 2, "polygon": 2, "star": 2, "arc": 3, "spline": 4,
    "dimension": 2,
}

INPUTS = {
    "edit_curve": (("Center X", "Center Y", "X radius", "Y radius", "Rotation (°)", "Start (°)", "Sweep (°)"), "0, 0, 1, 1, 0, 0, 90"),
    "angular_dimension": (("First ray X", "First ray Y", "Vertex X", "Vertex Y", "Second ray X", "Second ray Y", "Arc radius"),
                          "2, 0, 0, 0, 0, 2, 1"),
    "texture": (("Stroke spacing", "Stroke angle (°)"), "0.125, 45"),
    "distort": (("Shear factor", "Vertical shear (0/1)"), "0.25, 0"),
    "plates": (("Plate width", "Plate height", "Columns", "Rows", "Gap", "Label prefix"),
               "2, 1, 3, 2, 0.125, Part"),
    "text": (("Text", "Baseline X", "Baseline Y", "Cap height", "Font family", "Rotation (°)"),
             "Text, 0, 0, 0.5, Sans Serif, 0"),
    "boxed_text": (("Text", "Baseline X", "Baseline Y", "Cap height", "Font family", "Rotation (°)", "Maximum width", "Maximum height"),
                   "Text, 0, 0, 0.5, Sans Serif, 0, 2, 1"),
    "space_text": (("Character spacing", "Curvature (°)"), "0.04, 30"),
    "path_array": (("Positions", "Align to tangent (0/1)"), "5, 1"),
    "extend": (("Length to add", "Endpoint (1 or 2)"), "0.25, 2"),
    "spline": (("Start X", "Start Y", "Control 1 X", "Control 1 Y", "Control 2 X", "Control 2 Y", "End X", "End Y"), "0, 0, 1, 2, 3, 2, 4, 0"),
    "dimension": (("Start X", "Start Y", "End X", "End Y", "Offset"), "0, 0, 2, 0, 0.35"),
    "circle": (("Center X", "Center Y", "Radius / diameter"), "0, 0, 1"),
    "ellipse": (("Center X", "Center Y", "X radius", "Y radius", "Rotation (°)"), "0, 0, 2, 1, 0"),
    "arc": (("Center X", "Center Y", "Radius", "Start angle (°)", "Sweep angle (°)"), "0, 0, 1, 0, 90"),
    "rectangle_size": (("Anchor X", "Anchor Y", "Width", "Height", "Rotation (°)"), "0, 0, 2, 1, 0"),
    "polygon": (("Center X", "Center Y", "Radius", "Sides", "Rotation (°)"), "0, 0, 1, 6, 0"),
    "star": (("Center X", "Center Y", "Outer radius", "Inner radius", "Points", "Rotation (°)"), "0, 0, 2, 1, 5, 90"),
    "array": (("X spacing", "Y spacing", "Copies"), "1, 0, 3"),
    "polar_array": (("Angle step (°)", "Copies"), "45, 3"),
    "line": (("X start", "Y start", "X end", "Y end"), "0, 0, 1, 0"),
    "rectangle": (("X first corner", "Y first corner", "X opposite corner", "Y opposite corner"), "0, 0, 2, 1"),
    "square": (("X first corner", "Y first corner", "Side length"), "0, 0, 1"),
    "move": (("ΔX", "ΔY"), "1, 0"),
    "rotate": (("Angle in degrees",), "90"),
    "scale": (("Scale factor",), "2"),
    "offset": (("Left offset", "Curve tolerance"), "0.125, 0.001"),
}


def vectors(tool, points, fields, selected, units):
    if tool == "edit_curve":
        values = list(map(float, fields))
        return [Curve(*(value/units for value in values[:4]), *values[4:])]
    if tool == "plates":
        w, h, gap = float(fields[0])/units, float(fields[1])/units, float(fields[4])/units
        cols, rows = int(fields[2]), int(fields[3])
        if w <= 0 or h <= 0 or gap < 0 or min(cols, rows) < 1 or cols*rows > 500:
            raise ValueError("Use positive plate dimensions, nonnegative gap, and 1–500 plates.")
        output = []
        for row in range(rows):
            for col in range(cols):
                x, y = col*(w+gap), row*(h+gap)
                output.extend(segments([(x, y), (x+w, y), (x+w, y+h), (x, y+h)], True))
                output.append(Lettering(x+w*.08, y+h*.4, f"{fields[5]} {row*cols+col+1}", h*.2, width_limit=w*.84))
        return output
    if tool == "texture":
        return vector_texture(selected, float(fields[0])/units, float(fields[1]), "Drawing")
    if tool == "distort":
        factor, axis = float(fields[0]), int(fields[1])
        if axis not in (0, 1):
            raise ValueError("Enter 0 for horizontal or 1 for vertical shear.")
        return [shear(entity, factor, bool(axis)) for entity in selected]
    if tool in ("text", "boxed_text"):
        text, x, y, height, family, rotation, *width = fields
        return [Lettering(float(x)/units, float(y)/units, text, float(height)/units, family,
                          float(rotation), width_limit=float(width[0])/units if width else 0,
                          height_limit=float(width[1])/units if len(width) > 1 else 0)]
    if tool == "space_text":
        from dataclasses import replace
        space, angle = float(fields[0])/units, float(fields[1])
        return [replace(entity, spacing=space, curvature=angle, curve_radius=0, guide_points=()) for entity in selected if isinstance(entity, Lettering)]
    if tool == "spline":
        values = (value for point in points for value in point) if points else (float(text) / units for text in fields)
        return [Bezier(*values)]
    if tool == "angular_dimension":
        ax, ay, vx, vy, bx, by, radius = [float(value)/units for value in fields]
        if radius <= 0:
            raise ValueError("Dimension arc radius must be positive.")
        return [Dimension(ax, ay, bx, by, offset=radius, mode="angular", vertex=(vx, vy))]
    if tool == "dimension":
        if not points:
            values = [float(value) / units for value in fields]
            points = [tuple(values[:2]), tuple(values[2:4])]
        return [Dimension(*points[0], *points[1], offset=float(fields[4]) / units)]
    if tool in ("circle", "ellipse", "arc", "rectangle_size", "polygon", "star"):
        if points:
            x, y = points[0]
            u, v = points[1]
            if tool == "circle":
                radius = hypot(u - x, v - y)
                return [Curve(x, y, radius, radius)]
            if tool == "ellipse":
                return [Curve(x, y, abs(u - x), abs(v - y))]
            if tool == "arc":
                return [arc_through(*points)]
        values = [float(value) for value in fields[:5]] if tool == "rectangle_size" else [float(value) for value in fields]
        x, y = (value / units for value in values[:2])
        if tool == "circle":
            radius = values[2] / units
            return [Curve(x, y, radius, radius)]
        if tool == "ellipse":
            return [Curve(x, y, values[2] / units, values[3] / units, values[4])]
        if tool == "arc":
            radius = values[2] / units
            return [Curve(x, y, radius, radius, start=values[3], sweep=values[4])]
        if tool == "polygon":
            return outline(x, y, values[2] / units, values[2] / units, values[3], values[4])
        if tool == "star":
            return outline(x, y, values[2] / units, values[3] / units, values[4], values[5])
        w, h = values[2] / units, values[3] / units
        anchor, corner, size = fields[5:] if len(fields) > 5 else ("Lower left", "Sharp", "0")
        ax, ay = {"Lower left": (0, 0), "Lower right": (w, 0), "Center": (w/2, h/2),
                  "Upper left": (0, h), "Upper right": (w, h)}[anchor]
        outlines = rectangle_outline(w, h, float(size)/units, corner)
        return [move(rotate(move(edge, -ax, -ay), values[4]), x, y) for edge in outlines]
    if tool in ("line", "rectangle", "square") and not points:
        values = [float(text) / units for text in fields]
        points = [tuple(values[:2])]
        points.append(tuple(values[2:]) if tool != "square" else (values[0] + values[2], values[1] + values[2]))
    if tool in ("rectangle", "square"):
        (a, b), (c, d) = points
        points = [(a, b), (c, b), (c, d), (a, d), (a, b)]
    if tool in ("line", "polyline", "rectangle", "square"):
        if len(points) < 2:
            raise ValueError("Enter at least two distinct vertices.")
        return [Line(*start, *end) for start, end in zip(points, points[1:])]
    if not selected:
        raise ValueError("Select one or more lines first.")
    if tool == "path_array":
        count, follow = int(fields[0]), int(fields[1])
        if follow not in (0, 1):
            raise ValueError("Enter 0 or 1 for tangent alignment.")
        return path_copies(selected, count, bool(follow))
    if tool == "extend":
        distance, endpoint = float(fields[0]) / units, int(fields[1])
        if endpoint not in (1, 2):
            raise ValueError("Choose endpoint 1 or 2.")
        return [extend_line(entity, distance, endpoint - 1) for entity in selected]
    if tool == "move":
        dx, dy = (float(value) / units for value in fields)
        return [move(entity, dx, dy) for entity in selected]
    if tool == "rotate":
        angle = float(fields[0])
        return [rotate(entity, angle) for entity in selected]
    if tool == "scale":
        factor = float(fields[0])
        return [scale(entity, factor) for entity in selected]
    if tool in ("array", "polar_array"):
        copies = int(fields[-1])
        if not 1 <= copies <= 100 or copies * len(selected) > 20000:
            raise ValueError("Choose 1–100 copies and at most 20,000 resulting entities.")
        if tool == "array":
            dx, dy = (float(value) / units for value in fields[:2])
            return [move(entity, i * dx, i * dy) for i in range(1, copies + 1) for entity in selected]
        angle = float(fields[0])
        return [rotate(entity, i * angle) for i in range(1, copies + 1) for entity in selected]
    delta = float(fields[0]) / units
    tolerance = float(fields[1]) / units if len(fields) > 1 else 0.001
    return offset_entities(selected, delta, tolerance)


class Precision(QWidget):
    changed = Signal()
    apply = Signal()
    cancel = Signal()

    def __init__(self, tool, title, units):
        super().__init__()
        self.points = []
        self.parameters_changed = False
        self.tool = tool
        self.units = units
        panel = QVBoxLayout(self)
        panel.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(title)
        panel.addWidget(group)
        form = QFormLayout(group)
        if tool == "path_array":
            instructions = QLabel("Selected source first; last entity in drawing order is the guide.")
            instructions.setWordWrap(True)
            form.addRow(instructions)
        self.fields = []
        if tool == "polyline":
            field = QLineEdit("0,0; 1,0; 2,0.5")
            field.setToolTip("Separate X,Y vertices with semicolons")
            field.textChanged.connect(self.mark_changed)
            form.addRow("Vertices", field)
            self.fields.append(field)
        else:
            labels, defaults = INPUTS[tool]
            for label, value in zip(labels, defaults.split(", ")):
                if tool == "boxed_text" and label == "Text":
                    field = QPlainTextEdit(value)
                    field.setMaximumHeight(56)
                    field.textChanged.connect(self.mark_changed)
                elif tool in ("text", "boxed_text") and label == "Font family":
                    self.font_family = QComboBox()
                    self.font_family.setEditable(True)
                    self.font_family.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                    self.font_family.addItems(installed_font_families())
                    self.font_family.setEditText(value)
                    field = self.font_family.lineEdit()
                    form.addRow(label, self.font_family)
                    self.fields.append(field)
                    continue
                else:
                    field = QLineEdit(value)
                    field.textChanged.connect(self.mark_changed)
                form.addRow(label, field)
                self.fields.append(field)
        if tool in ("text", "boxed_text"):
            self.font_style = QComboBox()
            self.font_sample = QLabel()
            self.font_sample.setWordWrap(True)
            self.font_sample.setMinimumHeight(42)
            form.addRow("Font style", self.font_style)
            form.addRow(self.font_sample)
            self.font_family.currentTextChanged.connect(self.font_family_changed)
            self.font_style.currentIndexChanged.connect(self.mark_changed)
            self.changed.connect(self.refresh_font_sample)
            self.set_font_style("")
            self.refresh_font_sample()
        if tool == "rectangle_size":
            self.rectangle_anchor = QComboBox()
            self.rectangle_anchor.addItems(("Lower left", "Lower right", "Center", "Upper left", "Upper right"))
            self.rectangle_corner = QComboBox()
            self.rectangle_corner.addItems(("Sharp", "Round", "Chamfer"))
            self.rectangle_size = QLineEdit("0.125")
            self.rectangle_size.setEnabled(False)
            self.rectangle_anchor.currentIndexChanged.connect(self.mark_changed)
            self.rectangle_corner.currentIndexChanged.connect(self.rectangle_corner_changed)
            self.rectangle_size.textChanged.connect(self.mark_changed)
            form.addRow("Anchor", self.rectangle_anchor)
            form.addRow("Corners", self.rectangle_corner)
            form.addRow("Corner size", self.rectangle_size)
        if tool == "circle":
            self.diameter = QCheckBox("Enter diameter")
            self.diameter.toggled.connect(self.mark_changed)
            form.addRow(self.diameter)
        if tool in GRAPHICAL:
            self.graphical = QCheckBox("Pick points on canvas")
            self.graphical.setChecked(True)
            self.graphical.toggled.connect(self.reset_points)
            form.addRow(self.graphical)
        message = QLabel()
        message.setWordWrap(True)
        self.message = message
        form.addRow(message)
        buttons = QHBoxLayout()
        for name, handler in (("Apply", self.apply.emit), ("Cancel", self.cancel.emit)):
            button = QPushButton(name)
            button.setMinimumHeight(25)
            button.clicked.connect(handler)
            buttons.addWidget(button)
        form.addRow(buttons)
        for field in self.fields:
            if isinstance(field, QLineEdit):
                field.setMinimumHeight(20)

    def set_font_style(self, preferred):
        family = self.font_family.currentText()
        styles = sorted(set(QFontDatabase.styles(family)), key=str.casefold) if font_available(family) else []
        with QSignalBlocker(self.font_style):
            self.font_style.clear()
            self.font_style.addItem("Default", "")
            for style in styles:
                self.font_style.addItem(style, style)
            if preferred and preferred not in styles:
                self.font_style.addItem(f"{preferred} (unavailable)", preferred)
            self.font_style.setCurrentIndex(max(0, self.font_style.findData(preferred)))

    def font_family_changed(self, *_):
        self.set_font_style(self.font_style.currentData() or "")
        self.mark_changed()

    def refresh_font_sample(self):
        family = self.font_family.currentText()
        style = self.font_style.currentData() or ""
        font = make_lettering_font(family, style)
        font.setPointSize(14)
        self.font_sample.setFont(font)
        text = self.fields[0]
        sample = text.toPlainText() if isinstance(text, QPlainTextEdit) else text.text()
        self.font_sample.setTextFormat(Qt.TextFormat.PlainText)
        self.font_sample.setText(sample[:160])
        missing = not font_available(family) or (style and style not in QFontDatabase.styles(family))
        self.font_sample.setToolTip("Font or style unavailable on this computer. Showing a fallback preview."
                                    if missing else "")

    def mark_changed(self, *_):
        self.parameters_changed = True
        self.changed.emit()

    def rectangle_corner_changed(self, index):
        self.rectangle_size.setEnabled(index != 0)
        self.mark_changed()

    def reset_points(self):
        self.points.clear()
        self.changed.emit()

    def graphical_values(self, points):
        tool, factor = self.tool, self.units
        x, y = points[0]
        u, v = points[-1]
        dx, dy = u-x, v-y
        radius = hypot(dx, dy)
        angle = degrees(atan2(dy, dx))
        if tool == "circle":
            return [x*factor, y*factor, radius*factor*(2 if self.diameter.isChecked() else 1)]
        if tool == "ellipse":
            return [x*factor, y*factor, abs(dx)*factor, abs(dy)*factor, 0]
        if tool == "square":
            size = max(abs(dx), abs(dy))
            return [(x-size if dx < 0 else x)*factor, (y-size if dy < 0 else y)*factor, size*factor]
        if tool == "polygon":
            return [x*factor, y*factor, radius*factor, self.fields[3].text(), angle]
        if tool == "polyline":
            return ["; ".join(f"{a*factor:.15g},{b*factor:.15g}" for a, b in points)]
        if tool == "arc":
            arc = arc_through(*points)
            return [arc.z1*factor, arc.x1*factor, arc.major*factor, arc.start, arc.sweep]
        if tool == "star":
            outer, inner = map(float, (self.fields[2].text(), self.fields[3].text()))
            ratio = inner/outer if 0 < inner < outer else .5
            return [x*factor, y*factor, radius*factor, radius*ratio*factor, self.fields[4].text(), angle]
        if tool == "rectangle_size":
            h, w = abs(dy), abs(dx)
            lo_x, lo_y = min(x, u), min(y, v)
            ax, ay = ((lo_x, lo_y), (lo_x+w, lo_y), (lo_x+w/2, lo_y+h/2),
                      (lo_x, lo_y+h), (lo_x+w, lo_y+h))[self.rectangle_anchor.currentIndex()]
            return [ax*factor, ay*factor, w*factor, h*factor, 0]
        return [value*factor for point in points for value in point]

    def pick(self, x, y):
        if self.points and self.points[-1] == (x, y) and self.tool == "polyline":
            return False
        self.points.append((x, y))
        if len(self.points) < GRAPHICAL[self.tool]:
            if self.tool not in ("polyline", "arc", "square", "rectangle_size"):
                index = (len(self.points)-1)*2
                self.set_coordinates((x*self.units, y*self.units), index)
            self.changed.emit()
            return False
        try:
            values = self.graphical_values(self.points)
            output = self.output([], values=values)
        except (ValueError, ArithmeticError) as error:
            self.points.pop()
            self.message.setText(str(error))
            return False
        self.set_coordinates(values)
        self.changed.emit()
        return bool(output) and self.tool != "polyline"

    def set_coordinates(self, values, index=0):
        for field, value in zip(self.fields[index:], values):
            with QSignalBlocker(field):
                text = f"{value:.15g}" if isinstance(value, float) else str(value)
                if isinstance(field, QPlainTextEdit):
                    field.setPlainText(text)
                else:
                    field.setText(text)

    def output(self, selected, cursor=None, values=None):
        fields = [field.toPlainText() if isinstance(field, QPlainTextEdit) else field.text() for field in self.fields]
        if values is not None:
            fields[:len(values)] = [str(value) for value in values]
        points = []
        if cursor is not None and self.points:
            points = [*self.points, cursor]
            if len(points) < GRAPHICAL[self.tool]:
                return vectors("polyline", points, [], [], self.units)
            graphical = self.graphical_values(points)
            fields[:len(graphical)] = [str(value) for value in graphical]
            points = []
        if self.tool == "polyline":
            points = [tuple(float(value) / self.units for value in pair.split(",")) for pair in fields[0].split(";")]
            if any(len(point) != 2 for point in points):
                raise ValueError("Enter each vertex as X,Y.")
        if self.tool == "circle" and self.diameter.isChecked():
            fields[2] = str(float(fields[2]) / 2)
        if self.tool == "rectangle_size":
            corner = self.rectangle_corner.currentText()
            fields.extend((self.rectangle_anchor.currentText(), corner, self.rectangle_size.text() if corner != "Sharp" else "0"))
        result = vectors(self.tool, points, fields, selected, self.units)
        if self.tool in ("text", "boxed_text"):
            from dataclasses import replace

            style = self.font_style.currentData() or ""
            return [replace(result[0], style_name=style)]
        return result

    def dimensions(self, entities):
        boxes = [bounds(entity) for entity in entities]
        w = max(box[2] for box in boxes) - min(box[0] for box in boxes)
        h = max(box[3] for box in boxes) - min(box[1] for box in boxes)
        return f"{w*self.units:.5g} × {h*self.units:.5g} {'mm' if self.units != 1 else 'in'}"


def dock(window, title, name, content, area):
    widget = QDockWidget(title, window)
    widget.setObjectName(name)
    widget.setWidget(content)
    window.addDockWidget(area, widget)
    widget.hide()
    return widget


class ToolPanel(QScrollArea):
    def __init__(self, actions):
        super().__init__()
        self.setWidgetResizable(True)
        self.setMinimumWidth(246)
        panel = QWidget()
        panel.setObjectName("sidePanel")
        self.setWidget(panel)
        self.column = QVBoxLayout(panel)
        self.column.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.column.setContentsMargins(8, 4, 8, 8)
        self.column.setSpacing(5)
        self.precision = None
        for title, tools in TOOL_GROUPS.items():
            heading = QLabel(title)
            heading.setObjectName("toolHeading")
            self.column.addWidget(heading)
            group = QWidget()
            grid = QGridLayout(group)
            grid.setContentsMargins(2, 0, 2, 3)
            grid.setSpacing(2)
            for index, (key, name) in enumerate(tools):
                button = QToolButton()
                button.setIconSize(QSize(24, 24))
                button.setFixedSize(32, 30)
                button.setObjectName(key)
                if key in actions:
                    button.setDefaultAction(actions[key])
                    alternatives = {"line": ("line", "polyline"), "rectangle": ("rectangle_size", "rectangle", "square"),
                                    "dimension": ("dimension", "linked_dimension", "radius_dimension", "diameter_dimension", "angular_dimension")}
                    if key in alternatives:
                        menu = QMenu(button)
                        for option in alternatives[key]:
                            menu.addAction(actions[option])
                        button.setMenu(menu)
                        button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
                        if key == "rectangle":
                            button.setDefaultAction(actions["rectangle_size"])
                else:
                    button.setIcon(tool_icon(key))
                    button.setEnabled(False)
                    button.setToolTip(f"{name} · unavailable")
                button.setAccessibleName(name)
                grid.addWidget(button, index // 6, index % 6)
            self.column.addWidget(group)
        self.column.addStretch()

    def set_precision(self, editor):
        if self.precision is not None:
            self.column.removeWidget(self.precision)
            self.precision.hide()
            self.precision.deleteLater()
        self.precision = editor
        if editor is not None:
            self.column.insertWidget(0, editor)
            editor.setMinimumHeight(editor.sizeHint().height()+6)
            self.verticalScrollBar().setValue(0)
