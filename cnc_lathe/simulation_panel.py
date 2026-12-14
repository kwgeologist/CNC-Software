"""Interactive replay and diagnostics for sequential machining operations."""
from dataclasses import replace
from math import hypot

from PySide6.QtCore import QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QSlider, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from cnc_lathe.machining_art import PANEL_STYLE, control_icon
from cnc_lathe.machining_panel import PathView
from cnc_lathe.stock_simulation import StockSimulation
from cnc_lathe.turning_view import TurningView


def finding_category(message):
    if "protected" in message:
        return "Overcut"
    if "intersects remaining" in message or "support" in message:
        return "Interference"
    if "travel" in message.lower() or "workholding" in message:
        return "Machine limits"
    return "Cut engagement"


class SimulationPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(PANEL_STYLE)
        self.state = None
        self.paths = {}
        self.frames = []
        self.playhead = 0
        self.fraction = 0
        self.inspect_index = None
        self.timer = QTimer(self, interval=32)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.animate)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        layout.addLayout(header)
        self.operations = QComboBox()
        self.passes = QComboBox()
        self.operations.currentIndexChanged.connect(self.filter_operation)
        self.passes.currentIndexChanged.connect(self.filter_pass)
        header.addWidget(self.operations)
        header.addWidget(self.passes)
        self.artwork_controls = {}
        for text, handler, icon in (("Play", self.play, "select"), ("Pause", self.timer.stop, "stop"),
                                    ("Restart", self.restart, "undo"), ("Step", self.step, "redo"),
                                    ("Fit view", self.fit, "fit")):
            button = QPushButton(text)
            button.setIcon(control_icon(text))
            self.artwork_controls[text] = button
            button.setIconSize(QSize(22, 22))
            if text == "Play":
                button.setObjectName("primaryMachining")
            button.clicked.connect(handler)
            header.addWidget(button)
        self.speed = QComboBox()
        for value in (.25, .5, 1, 2, 4, 10):
            self.speed.addItem(f"{value:g}×", value)
        self.speed.setCurrentIndex(2)
        self.speed.setToolTip("Animation speed multiplier")
        header.addWidget(self.speed)
        header.addStretch()
        true_scale = QCheckBox("True scale")
        true_scale.toggled.connect(lambda value: self.view.set_true_scale(value))
        header.addWidget(true_scale)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setObjectName("statusStrip")
        layout.addWidget(self.status)
        split = QSplitter(Qt.Orientation.Horizontal)
        self.view = PathView()
        self.rotational = TurningView()
        self.views = QStackedWidget()
        self.views.addWidget(self.view)
        self.views.addWidget(self.rotational)
        split.addWidget(self.views)
        display = QHBoxLayout()
        layout.insertLayout(1, display)
        view_mode = self.view_mode = QComboBox()
        view_mode.addItems(("Analytical 2D", "Rotational 3D"))
        view_mode.setCurrentIndex(1)
        self.views.setCurrentIndex(1)
        display.addWidget(view_mode)
        orientations = QComboBox()
        orientations.addItems(("Isometric", "Front", "Top", "Spindle end"))
        orientations.currentTextChanged.connect(self.rotational.orient)
        display.addWidget(orientations)
        for text, factor in (("Zoom in", 1.22), ("Zoom out", 1/1.22)):
            button = QPushButton("+" if factor > 1 else "−")
            button.setAccessibleName(text)
            button.setToolTip(text)
            button.clicked.connect(lambda _, ratio=factor: self.zoom(ratio))
            display.addWidget(button)
        path_toggle = QCheckBox("Toolpaths")
        path_toggle.toggled.connect(self.toggle_paths)
        display.addWidget(path_toggle)
        analysis = QCheckBox("Analysis colors")
        analysis.setChecked(True)
        analysis.toggled.connect(self.toggle_analysis)
        display.addWidget(analysis)
        fixtures = QCheckBox("Illustrative fixtures")
        fixtures.setChecked(True)
        fixtures.toggled.connect(self.toggle_fixtures)
        display.addWidget(fixtures)
        display.addStretch()
        view_mode.currentIndexChanged.connect(self.change_view)
        side = QWidget()
        sidebar = QVBoxLayout(side)
        self.finding_title = QLabel("Movement diagnostics")
        self.finding_title.setObjectName("panelTitle")
        sidebar.addWidget(self.finding_title)
        self.finding_summary = QLabel("No inspected movements")
        self.finding_summary.setObjectName("findingSummary")
        self.finding_summary.setWordWrap(True)
        sidebar.addWidget(self.finding_summary)
        self.categories = QComboBox()
        self.categories.addItems(("All findings", "Overcut", "Interference", "Machine limits", "Cut engagement"))
        self.categories.currentTextChanged.connect(self.filter_findings)
        sidebar.addWidget(self.categories)
        self.severity = QComboBox()
        self.severity.addItems(("All severities", "Critical", "Warning", "Information"))
        self.severity.currentTextChanged.connect(self.filter_findings)
        sidebar.addWidget(self.severity)
        self.diagnostic_operations = QComboBox()
        self.diagnostic_operations.currentIndexChanged.connect(self.filter_findings)
        sidebar.addWidget(self.diagnostic_operations)
        self.findings_added = 0
        self.diagnostics = QListWidget()
        self.diagnostics.setObjectName("motionFindings")
        self.diagnostics.setMinimumWidth(320)
        self.diagnostics.setWordWrap(True)
        self.diagnostics.setAlternatingRowColors(True)
        self.diagnostics.itemActivated.connect(self.jump)
        self.diagnostics.itemClicked.connect(self.jump)
        sidebar.addWidget(self.diagnostics)
        split.addWidget(side)
        split.setSizes([980, 370])
        layout.addWidget(split, 1)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.valueChanged.connect(self.scrub)
        layout.addWidget(self.slider)
        legend = QLabel('Original stock outline · <span style="color:#547787">■ Remaining stock</span> · '
                        '<span style="color:#be8236">■ Remaining above target</span> · '
                        '<span style="color:#a93e49">■ Overcut</span> · Dark line: finished CAD section')
        layout.addWidget(legend)

    def refresh_artwork(self):
        for label, button in self.artwork_controls.items():
            button.setIcon(control_icon(label))

    def zoom(self, factor):
        if self.views.currentIndex():
            self.rotational.zoom = min(20, max(.25, self.rotational.zoom*factor))
            self.rotational.update()
        else:
            self.view.zoom_factor = min(20, max(.25, self.view.zoom_factor*factor))
            self.view.update()

    def change_view(self, index):
        with QSignalBlocker(self.view_mode):
            self.view_mode.setCurrentIndex(index)
        self.views.setCurrentIndex(index)
        self.render()

    def toggle_paths(self, checked):
        self.rotational.show_paths = checked
        self.render()

    def toggle_analysis(self, checked):
        self.rotational.show_analysis = checked
        self.rotational.update()

    def toggle_fixtures(self, checked):
        self.rotational.show_fixtures = checked
        self.rotational.update()

    def filter_findings(self, *_):
        visible = 0
        for i in range(self.diagnostics.count()):
            item = self.diagnostics.item(i)
            shown = self.finding_visible(item)
            item.setHidden(not shown)
            visible += shown
        self.finding_summary.setText(f"{visible} shown of {self.diagnostics.count()} findings")

    def finding_visible(self, item):
        role = Qt.ItemDataRole.UserRole
        return (self.categories.currentText() in ("All findings", item.data(role+1))
                and self.severity.currentText() in ("All severities", item.data(role+2))
                and self.diagnostic_operations.currentData() in (None, item.data(role+3)))

    def fit(self):
        if self.views.currentIndex():
            self.rotational.zoom = 1
            self.rotational.origin *= 0
            self.rotational.update()
        else:
            self.view.reset_view()

    def set_paths(self, model, paths, x_mode="unconfirmed"):
        self.timer.stop()
        self.paths = dict(paths)
        self.state = StockSimulation(model, self.paths)
        self.view.stock = model.stock
        self.rotational.set_stock(model.stock)
        self.view.clearance = model.setup.clearance
        self.view.controller_x = x_mode
        self.diagnostics.clear()
        self.findings_added = 0
        self.finding_title.setText("Movement diagnostics")
        self.finding_summary.setText("No inspected movements")
        with QSignalBlocker(self.operations):
            self.operations.clear()
            self.operations.addItem("All operations", None)
            for index, path in self.paths.items():
                self.operations.addItem(path.operation, index)
        with QSignalBlocker(self.diagnostic_operations):
            self.diagnostic_operations.clear()
            self.diagnostic_operations.addItem("All diagnostic operations", None)
            for index, path in self.paths.items():
                self.diagnostic_operations.addItem(path.operation, index)
        self.filter_operation()

    def filter_operation(self, *_):
        op = self.operations.currentData()
        selected = [event for event in self.state.events if op is None or event.operation == op] if self.state else []
        with QSignalBlocker(self.passes):
            self.passes.clear()
            self.passes.addItem("All passes", None)
            for number in sorted({event.motion.pass_number for event in selected}):
                self.passes.addItem(f"Pass {number}", number)
        self.filter_pass()

    def filter_pass(self, *_):
        self.timer.stop()
        self.inspect_index = None
        operation = self.operations.currentData()
        number = self.passes.currentData()
        self.frames = [index for index, event in enumerate(self.state.events)
                       if (operation is None or event.operation == operation)
                       and (number is None or event.motion.pass_number == number)] if self.state else []
        with QSignalBlocker(self.slider):
            self.slider.setRange(0, len(self.frames))
            self.slider.setValue(0)
        self.playhead = 0
        self.fraction = 0
        self.view.paths = [replace(path, motions=()) for path in self.paths.values()]
        self.render()

    def play(self):
        if self.frames:
            self.inspect_index = None
            if self.playhead == len(self.frames):
                self.restart()
            self.timer.start()

    def restart(self):
        self.scrub(0)

    def scrub(self, frame):
        self.timer.stop()
        self.playhead = frame
        self.inspect_index = None
        self.fraction = 0
        self.render()

    def step(self):
        self.timer.stop()
        self.advance()

    def advance(self):
        if self.playhead >= len(self.frames):
            self.timer.stop()
            return
        self.playhead += 1
        self.inspect_index = None
        self.fraction = 0
        with QSignalBlocker(self.slider):
            self.slider.setValue(self.playhead)
        self.render()

    def animate(self):
        if self.playhead >= len(self.frames):
            self.timer.stop()
            return
        seconds = self.timer.interval()/1000
        # Use one time budget across short moves. Evaluate stock only once per displayed frame.
        for _ in range(24):
            motion = self.state.events[self.frames[self.playhead]].motion
            length = hypot(*(b-a for a, b in zip(motion.start, motion.end)))
            speed = (motion.feed or (40 if motion.kind == "Rapid" else 8))*self.speed.currentData()
            duration = max(.002, length*6/speed)
            remaining = duration*(1-self.fraction)
            if seconds < remaining:
                self.fraction += seconds/duration
                break
            seconds -= remaining
            self.fraction = 0
            self.playhead += 1
            if self.playhead >= len(self.frames):
                self.timer.stop()
                break
        with QSignalBlocker(self.slider):
            self.slider.setValue(self.playhead)
        self.render()

    def jump(self, item):
        index = item.data(Qt.ItemDataRole.UserRole)
        if index not in self.frames:
            self.operations.setCurrentIndex(0)
            if self.passes.currentIndex() != 0:
                self.passes.setCurrentIndex(0)
        if index in self.frames:
            frame = self.frames.index(index)+1
            self.slider.setValue(frame)
            self.inspect_index = index
            self.render()

    def render(self):
        if not self.state or not self.frames:
            self.status.setText("Generate toolpaths in Machining to simulate the operation sequence.")
            self.view.stock_overlay = ()
            self.view.active_tool = None
            self.view.update()
            self.rotational.set_section(self.state.original if self.state else None, None, None, None)
            return
        final = self.playhead == len(self.frames)
        index = self.frames[-1]+1 if final else self.frames[self.playhead]
        inspected = self.inspect_index
        stock = self.state.seek(inspected+1 if inspected is not None else index)
        if inspected is None and not final and self.fraction:
            stock = self.state.interim(self.fraction)
        event = self.state.events[inspected if inspected is not None else index-1 if final else index]
        fraction = 1 if final or inspected is not None else self.fraction
        point = tuple(a+(b-a)*fraction for a, b in zip(event.motion.start, event.motion.end))
        self.view.active_tool = (event.path.tool, point)
        self.view.highlight = (event.motion.start, event.motion.end) if inspected is not None else None
        self.rotational.tool = event.path.tool
        target = self.state.target
        protected = not target.is_empty
        excess = stock.difference(target) if protected else stock
        if protected:
            from shapely.geometry import box

            lo, _, hi, _ = target.bounds
            config = self.state.config.stock
            left, right = config.start+config.chuck, config.end-config.tail
            excess = excess.intersection(box(max(lo, left), 0, min(hi, right), config.radius))
        overcut = target.difference(stock)
        selected_paths = [replace(path, motions=tuple(m for m in path.motions
                                     if self.passes.currentData() in (None, m.pass_number)))
                          for op, path in self.paths.items() if self.operations.currentData() in (None, op)]
        if self.views.currentIndex():
            self.rotational.paths = tuple((m.start, m.end, "#88d9fd" if m.kind == "Cut" else "#99afc6")
                                          for path in selected_paths for m in path.motions) if self.rotational.show_paths else ()
            hazard = event.motion.start, event.motion.end
            if inspected is None and not any(f.event == (inspected if inspected is not None else index-1 if final else index)
                       and finding_category(f.message) in ("Interference", "Machine limits")
                       for f in self.state.diagnostics):
                hazard = None
            self.rotational.set_section(stock, excess if protected else None, overcut if protected else None, point, hazard)
        self.view.paths = selected_paths if self.rotational.show_paths else [replace(path, motions=()) for path in selected_paths]
        self.view.stock_overlay = ((stock, "#91acb8"), (excess, "#e5ba80" if protected else "#91acb8"), (overcut, "#c85d66"))
        self.view.update()
        self.status.setText(f"{event.path.operation} · Pass {event.motion.pass_number} · Motion {event.index+1} · "
                            f"{event.motion.kind} · Z {point[0]:.4f} in · Xr {point[1]:.4f} in\n"
                            f"Removed section {self.state.original.area-stock.area:.4f} in²"
                            + (f"  ·  Excess {excess.area:.4f} in²  ·  Overcut {overcut.area:.4f} in²" if protected else ""))
        added_findings = self.state.diagnostics[self.findings_added:]
        for finding in added_findings:
            linked = self.state.events[finding.event]
            category = finding_category(finding.message)
            severity = ("Critical" if category in ("Overcut", "Machine limits") else
                        "Warning" if category == "Interference" else "Information")
            row = QListWidgetItem(f"{severity.upper()}  /  {category.upper()}\n"
                                  f"{linked.path.operation}  ·  Move {linked.index+1}\n{finding.message}")
            row.setForeground(QColor({"Critical": "#9e3737", "Warning": "#875829",
                                     "Information": "#3e627b"}[severity]))
            row.setData(Qt.ItemDataRole.UserRole, finding.event)
            row.setData(Qt.ItemDataRole.UserRole+1, category)
            row.setData(Qt.ItemDataRole.UserRole+2, severity)
            row.setData(Qt.ItemDataRole.UserRole+3, linked.operation)
            self.diagnostics.addItem(row)
            row.setHidden(not self.finding_visible(row))
        self.findings_added = len(self.state.diagnostics)
        self.finding_title.setText(f"Movement diagnostics  ·  {self.findings_added}")
        if added_findings:
            self.filter_findings()
