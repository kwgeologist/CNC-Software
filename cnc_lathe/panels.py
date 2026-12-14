"""Opening screen and live drawing-sheet setup."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QSize, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFormLayout,
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu,
    QPushButton, QRadioButton, QToolButton, QScrollArea, QVBoxLayout, QWidget,
)

from cnc_lathe import __version__
from cnc_lathe.icons import tool_icon
from cnc_lathe.job import DATUMS, JOB_TYPES, MATERIALS, Z_ZEROS, Job, design_for_job
from cnc_lathe.sheet import Canvas, Sheet


STYLE = """
QMainWindow, QWidget#workbench { background: #e6ebef; color: #203247; }
QMenuBar, QToolBar, QStatusBar { background: #edf1f4; color: #203247; }
QMenuBar { border-bottom: 1px solid #c1ccd5; }
QToolBar { border-bottom: 1px solid #c1ccd5; padding: 3px; spacing: 5px; }
QToolButton { border: 1px solid transparent; border-radius: 2px; padding: 3px; }
QToolButton:hover { background: #eaf6ff; border-color: #9bbbd2; }
QToolButton:checked { background: #c1def0; border-color: #759cbb; }
QWidget#sidePanel { background: #dceaf3; color: #203247; }
QLabel#brand { font-size: 34px; font-weight: 700; color: #203d58; }
QLabel#toolHeading { font-weight: 650; color: #284760; border-top: 1px solid #b5c9d8; padding: 5px 3px 1px; }
QToolButton#startupCommand { padding: 3px 4px; text-align: left; }
QListWidget#recentProjects { background: transparent; border: none; }
QListWidget#recentProjects::item { padding: 3px; }
QListWidget#recentProjects::item:selected { background: #b7d7ec; color: #1d3b55; }
QPushButton#colorSwatch { min-height: 14px; max-height: 16px; text-align: left; }
QLabel#section { color: #2c4b66; font-weight: 650; padding-top: 7px; }
QLabel#rulerCorner { background: #e0e9f1; color: #44617b; }
QGroupBox { font-weight: 600; border: 1px solid #acc1d2; margin-top: 10px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 7px; padding: 0 3px; color: #284760; }
QPushButton { background: #f5f8fb; color: #203247; border: 1px solid #adc0ce; padding: 4px 8px; }
QPushButton:hover, QPushButton:focus { background: #e7f3fc; border-color: #628caf; }
QPushButton:pressed { background: #b9d8ec; }
QPushButton:disabled { color: #6c7a86; }
QLineEdit, QDoubleSpinBox, QComboBox, QListWidget, QTreeWidget {
    background: #ffffff; color: #203247; border: 1px solid #b5c5d2; }
QDockWidget::title { padding: 5px; background: #dbe8f2; color: #233f59; }
QTabBar::tab { padding: 6px 16px; background: #e2e8ee; color: #30495e; border-right: 1px solid #bccbd6; }
QTabBar::tab:selected { background: #c2dded; color: #1e405d; }
"""


class PartIllustration(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QPixmap(str(Path(__file__).with_name("art") / "spindle.png"))

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.fillRect(self.rect(), QColor("#bdc9d2"))
            if self.image.isNull():
                return
            scale = min(self.width() / self.image.width(), self.height() / self.image.height())
            width, height = self.image.width() * scale, self.image.height() * scale
            target = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
            painter.drawPixmap(target, self.image, QRectF(self.image.rect()))


class DatumMap(QWidget):
    """A miniature drawing sheet, with five keyboard-accessible datum points."""

    def __init__(self, datum):
        super().__init__()
        self.setFixedSize(123, 63)
        self.buttons = QButtonGroup(self)
        for name, (x, y) in DATUMS.items():
            radio = QRadioButton(self)
            text = name.replace("-", " ").title()
            radio.setToolTip(text)
            radio.setAccessibleName(text)
            radio.setProperty("datum", name)
            radio.setFixedSize(17, 17)
            radio.move(round(11 + 101 * x) - 8, round(10 + 43 * (1 - y)) - 8)
            self.buttons.addButton(radio)
            radio.setChecked(name == datum)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setPen(QPen(QColor("#677e92"), 1))
            painter.setBrush(QColor("#f5fafe"))
            painter.drawRect(QRectF(11, 10, 101, 43))
            painter.setPen(QPen(QColor("#b1c2d0"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(61, 11, 61, 52)
            painter.drawLine(12, 31, 111, 31)


def section(text):
    label = QLabel(text)
    label.setObjectName("section")
    return label


class Opening(QWidget):
    open_recent = Signal(str)
    remove_recent = Signal(str)

    def __init__(self, commands, reopen):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        panel = QWidget()
        panel.setObjectName("sidePanel")
        panel.setMinimumWidth(245)
        column = QVBoxLayout(panel)
        column.setContentsMargins(17, 15, 17, 15)
        logo = QLabel()
        logo.setPixmap(tool_icon("logo").pixmap(54, 54))
        column.addWidget(logo)
        brand = QLabel("CNC Lathe")
        brand.setObjectName("brand")
        column.addWidget(brand)
        column.addWidget(QLabel(f"CAD/CAM · {__version__}"))
        column.addWidget(section("Startup Tasks"))
        for key in ("new", "open", "import"):
            column.addWidget(self.command_row(commands[key]), alignment=Qt.AlignmentFlag.AlignLeft)
        column.addWidget(section("Recently Opened Files"))
        self.recent = QListWidget()
        self.recent.setObjectName("recentProjects")
        self.recent.setMinimumHeight(42)
        self.recent.setMaximumHeight(238)
        self.empty = QLabel("No recent projects")
        self.empty.setStyleSheet("color: #566f84; padding: 3px 1px;")
        column.addWidget(self.empty)
        self.recent.itemClicked.connect(lambda item: self.open_recent.emit(item.data(Qt.ItemDataRole.UserRole)))
        self.recent.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.recent.customContextMenuRequested.connect(self.context_menu)
        column.addWidget(self.recent)
        self.reopen = QCheckBox("Reopen last project at startup")
        self.reopen.setChecked(reopen)
        column.addWidget(self.reopen)
        column.addWidget(section("Help and Tutorials"))
        for key in ("getting_started", "manual", "tutorial", "about"):
            column.addWidget(self.command_row(commands[key]), alignment=Qt.AlignmentFlag.AlignLeft)
        column.addStretch()
        row.addWidget(panel, 23)
        row.addWidget(PartIllustration(), 77)

    def command_row(self, action):
        button = QToolButton()
        button.setObjectName("startupCommand")
        button.setDefaultAction(action)
        button.setIconSize(QSize(19, 19))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        return button

    def set_recents(self, paths):
        self.recent.clear()
        self.recent.setVisible(bool(paths))
        self.empty.setVisible(not paths)
        self.recent.setFixedHeight(max(42, min(238, len(paths) * 24 + 4)))
        for path in paths:
            item = QListWidgetItem(tool_icon("new"), Path(path).name)
            item.setToolTip(path)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recent.addItem(item)

    def context_menu(self, point):
        item = self.recent.itemAt(point)
        if item is None:
            return
        menu = QMenu(self)
        remove = menu.addAction("Remove from recent files")
        if menu.exec(self.recent.mapToGlobal(point)) == remove:
            self.remove_recent.emit(item.data(Qt.ItemDataRole.UserRole))


def number(low=-100000, high=100000):
    field = QDoubleSpinBox()
    field.setDecimals(5)
    field.setRange(low, high)
    field.setSingleStep(0.125)
    field.setKeyboardTracking(True)
    return field


class JobSetup(QWidget):
    accepted = Signal(object, bool)
    cancelled = Signal()

    def __init__(self, job, lines, layers=()):
        super().__init__()
        self.lines = lines
        self.layers = layers
        self.original = job
        self.colors = {name: getattr(job, name) for name in ("paper", "workspace", "vector")}
        self.scale = job.display_scale
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(298)
        panel = QWidget()
        panel.setObjectName("sidePanel")
        scroll.setWidget(panel)
        form = QVBoxLayout(panel)
        form.setContentsMargins(10, 9, 10, 9)
        form.addWidget(section("Job Setup"))
        job_type = QGroupBox("Job Type")
        type_row = QHBoxLayout(job_type)
        planar = QLabel()
        planar.setPixmap(tool_icon("setup").pixmap(35, 35))
        type_row.addWidget(planar)
        self.job_type = QComboBox()
        self.job_type.addItems(JOB_TYPES)
        self.job_type.setCurrentText(job.job_type)
        self.job_type.setToolTip("Drawing job metadata. All job types use the same planar XY sheet and leave lathe settings unchanged.")
        type_row.addWidget(self.job_type, 1)
        form.addWidget(job_type)
        size = QGroupBox("Job Size")
        size_form = QFormLayout(size)
        self.units = QComboBox()
        self.units.addItem("Inches", "in")
        self.units.addItem("Millimeters", "mm")
        self.units.setCurrentIndex(self.units.findData(job.units))
        self.width, self.height, self.thickness = (number(.00001 * self.scale, 100000 * self.scale) for _ in range(3))
        self.width.setValue(job.width * self.scale)
        self.height.setValue(job.height * self.scale)
        self.thickness.setValue(job.thickness * self.scale)
        size_form.addRow("Width (X)", self.width)
        size_form.addRow("Height (Y)", self.height)
        size_form.addRow("Thickness (Z)", self.thickness)
        units_row = QHBoxLayout()
        self.unit_buttons = QButtonGroup(self)
        for index, label in enumerate(("Inches", "Millimeters")):
            radio = QRadioButton(label)
            self.unit_buttons.addButton(radio, index)
            units_row.addWidget(radio)
        self.unit_buttons.button(self.units.currentIndex()).setChecked(True)
        self.unit_buttons.idClicked.connect(self.units.setCurrentIndex)
        self.units.currentIndexChanged.connect(lambda index: self.unit_buttons.button(index).setChecked(True))
        self.units.hide()
        size_form.addRow("Units", units_row)
        self.scale_design = QCheckBox("Scale design with job size")
        self.scale_design.setChecked(job.scale_design)
        self.scale_design.setToolTip("On an XY size change, scale all drawing geometry proportionally about the datum using the smaller size ratio.")
        size_form.addRow(self.scale_design)
        form.addWidget(size)

        z_zero = QGroupBox("Z Zero Position")
        z_form = QVBoxLayout(z_zero)
        self.z_zero = QComboBox()
        self.z_zero.addItems(Z_ZEROS)
        self.z_zero.setCurrentText(job.z_zero)
        self.z_zero.setToolTip("Drawing job metadata. This setting does not change Machining offsets.")
        z_form.addWidget(self.z_zero)
        form.addWidget(z_zero)

        datum = QGroupBox("XY Datum Position")
        datum_form = QVBoxLayout(datum)
        mapped = DatumMap(job.datum)
        self.datum = mapped.buttons
        datum_controls = QHBoxLayout()
        datum_controls.addWidget(mapped)
        offsets = QFormLayout()
        self.offset = QCheckBox("Use offset")
        self.offset.setChecked(job.use_offset)
        offsets.addRow(self.offset)
        self.x, self.y = (number(-100000 * self.scale, 100000 * self.scale) for _ in range(2))
        for name, control, value in [("X", self.x, job.offset_x), ("Y", self.y, job.offset_y)]:
            control.setValue(value * self.scale)
            control.setEnabled(job.use_offset)
            offsets.addRow(name, control)
        datum_controls.addLayout(offsets)
        datum_form.addLayout(datum_controls)
        form.addWidget(datum)

        appearance = QGroupBox("Appearance")
        appearance_form = QFormLayout(appearance)
        self.material = QComboBox()
        self.material.addItems(MATERIALS)
        self.material.setCurrentText(job.material)
        self.material.setToolTip("Sets the drawing paper color. Machining stock is configured separately.")
        appearance_form.addRow("Material", self.material)
        self.swatches = {}
        for name, label in (("paper", "Drawing"), ("workspace", "Workspace"), ("vector", "Vectors")):
            button = QPushButton("Choose…")
            button.setObjectName("colorSwatch")
            self.swatches[name] = button
            self.swatch(button, self.colors[name])
            button.clicked.connect(lambda checked=False, key=name, item=button: self.choose_color(key, item))
            appearance_form.addRow(label, button)
        self.grid = QCheckBox("Show grid")
        self.grid.setChecked(job.grid)
        appearance_form.addRow(self.grid)
        form.addWidget(appearance)
        self.default = QCheckBox("Save as default")
        form.addWidget(self.default)
        form.addStretch()
        controls = QHBoxLayout()
        for label, handler in (("OK", self.commit), ("Cancel", self.cancelled.emit)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            controls.addWidget(button)
        form.addLayout(controls)
        row.addWidget(scroll)
        self.canvas = Canvas()
        self.canvas.setInteractive(False)
        row.addWidget(Sheet(self.canvas), 1)
        for control in (self.width, self.height, self.thickness, self.x, self.y):
            control.valueChanged.connect(self.update_preview)
        self.datum.buttonClicked.connect(lambda _: self.update_preview())
        self.grid.toggled.connect(self.update_preview)
        self.scale_design.toggled.connect(self.update_preview)
        self.material.currentTextChanged.connect(self.change_material)
        self.offset.toggled.connect(self.x.setEnabled)
        self.offset.toggled.connect(self.y.setEnabled)
        self.offset.toggled.connect(self.update_preview)
        self.units.currentIndexChanged.connect(self.change_units)
        self.update_preview()

    def model(self):
        return Job(width=self.width.value() / self.scale, height=self.height.value() / self.scale,
                   units=self.units.currentData(), datum=self.datum.checkedButton().property("datum"),
                   use_offset=self.offset.isChecked(), offset_x=self.x.value() / self.scale,
                   offset_y=self.y.value() / self.scale, grid=self.grid.isChecked(), thickness=self.thickness.value()/self.scale,
                   job_type=self.job_type.currentText(), z_zero=self.z_zero.currentText(),
                   scale_design=self.scale_design.isChecked(), material=self.material.currentText(), **self.colors)

    def change_units(self):
        new_scale = 25.4 if self.units.currentData() == "mm" else 1
        for control in (self.width, self.height, self.thickness, self.x, self.y):
            control.blockSignals(True)
            value = control.value() * new_scale / self.scale
            control.setMaximum(100000 * new_scale)
            control.setMinimum((-100000 if control in (self.x, self.y) else .00001) * new_scale)
            control.setValue(value)
            control.blockSignals(False)
        self.scale = new_scale
        self.update_preview()

    def choose_color(self, name, button):
        color = QColorDialog.getColor(QColor(self.colors[name]), self)
        if color.isValid():
            self.colors[name] = color.name()
            if name == "paper":
                self.material.setCurrentText("Custom")
            self.swatch(button, color.name())
            self.update_preview()

    def change_material(self, name):
        color = MATERIALS[name]
        if color is not None:
            self.colors["paper"] = color
            self.swatch(self.swatches["paper"], color)
            self.update_preview()

    @staticmethod
    def swatch(button, color):
        tile = QPixmap(32, 13)
        tile.fill(QColor(color))
        from PySide6.QtGui import QIcon
        button.setIcon(QIcon(tile))
        button.setIconSize(QSize(32, 13))

    def update_preview(self):
        model = self.model()
        self.canvas.refresh(design_for_job(self.lines, self.original, model), model, fit=True, layers=self.layers)

    def showEvent(self, event):
        super().showEvent(event)
        self.canvas.fit_drawing()

    def commit(self):
        self.accepted.emit(self.model(), self.default.isChecked())
