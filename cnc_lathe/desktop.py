"""Desktop drawing workspace."""
import argparse
from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import QMimeData, QPointF, QRectF, QSettings, QStandardPaths, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QKeySequence, QTransform
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton, QPlainTextEdit, QToolButton, QInputDialog,
    QStackedWidget, QTabBar, QToolBar, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from cnc_lathe import __version__
from cnc_lathe.appearance import Appearance, WEIGHTS
from cnc_lathe.project import Dimension, Layer, Line, Machine, Project, decode_entity, encode_entity
from cnc_lathe.curves import Bezier, Curve
from cnc_lathe.geometry import aligned, boolean, bounding_outline, corner, edit_node, entity_length, fit_open_chain, join_open_edges, join_pair, mirror, move, nest_rectangular, trim_at, trim_to_boundary, validate_geometry, scale, group_bounds
from cnc_lathe.layer_panel import LayerPanel
from cnc_lathe.machining_panel import Inputs, MachiningPanel, SETUP_FIELDS
from cnc_lathe.simulation_panel import SimulationPanel
from cnc_lathe.toolbar_inventory import TOOL_GROUPS
from cnc_lathe.icons import tool_icon
from cnc_lathe.job import Job, design_for_job
from cnc_lathe.panels import JobSetup, Opening, STYLE
from cnc_lathe.sheet import Canvas, Sheet
from cnc_lathe.recovery import Recovery
from cnc_lathe.lettering import Lettering, fit_lettering, font_available, outlined
from cnc_lathe.reference_image import ReferenceImage, crop_image, image_to_png, load_image, trace_image
from cnc_lathe.workbench import Precision, ToolPanel, dock
from cnc_lathe.vector_parameters import vector_parameters


class MainWindow(QMainWindow):
    def __init__(self, settings=None, recovery_directory=None):
        super().__init__()
        self.project = Project()
        self.path = None
        self.dirty = False
        self.active = False
        self.last_workspace = 0
        self.drawing_dock_state = None
        self.settings = settings if settings is not None else QSettings("CNC Lathe", "CAD-CAM")
        if recovery_directory is None:
            base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
            recovery_directory = (Path(base) / "CNC Lathe" / "CAD-CAM" / "Recovery" if settings is None else
                                  Path(self.settings.fileName()).parent / "recovery")
        self.recovery = Recovery(recovery_directory)
        self.recovery_timer = QTimer(self)
        self.recovery_timer.setSingleShot(True)
        self.recovery_timer.setInterval(1500)
        self.recovery_timer.timeout.connect(self.autosave)
        self.recents = self.settings.value("recent", [], type=list)
        self.history, self.future, self.clipboard = [], [], []
        self.selection = []
        self.precision = None
        self.selection_editor = None
        self.interaction = None
        self.move_anchor = None
        self.snap = False
        self.orthogonal = False
        self.object_snap = False
        self.nudge_inches = self.settings.value("nudge_inches", .01, type=float)
        self.snap_pitch = self.settings.value("snap_pitch_inches", 0.0, type=float)
        self.decimals = self.settings.value("coordinate_decimals", 4, type=int)
        self.actions = {}
        self.setStyleSheet(STYLE)
        self.setWindowIcon(tool_icon("logo"))
        self.resize(1280, 760)
        geometry = self.settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.canvas = Canvas()
        selection_color = QColor(self.settings.value("selection_color", "#ff0000", type=str))
        if selection_color.isValid():
            self.canvas.selection_color = selection_color
        self.sheet = Sheet(self.canvas)
        self.stack.addWidget(self.sheet)
        self.canvas.coordinates.connect(self.show_coordinates)
        self.canvas.clicked.connect(self.pick_point)
        self.canvas.selected.connect(self.update_selection)
        self.canvas.context_requested.connect(self.show_vector_menu)
        self.canvas.selection_inspected.connect(self.inspect_vector_selection)
        self.canvas.node_moved.connect(self.move_node)
        self.canvas.drawing_finished.connect(self.finish_canvas_drawing)
        self.canvas.nudged.connect(self.nudge_selected)
        self.canvas.handle_moved.connect(self.drag_selection_handle)
        self.coordinates = QLabel("X 0.0000    Y 0.0000")
        self.coordinates.setMinimumWidth(183)
        self.unit_label = QLabel("Inches")
        self.statusBar().addPermanentWidget(self.coordinates)
        self.statusBar().addPermanentWidget(self.unit_label)

        file_menu = self.menuBar().addMenu("&File")
        edit = self.menuBar().addMenu("&Edit")
        view = self.menuBar().addMenu("&View")
        draw = self.menuBar().addMenu("&Draw")
        transform = self.menuBar().addMenu("&Transform")
        modify = self.menuBar().addMenu("&Modify")
        dimensions = self.menuBar().addMenu("&Dimensions")
        layer_menu = self.menuBar().addMenu("&Layers")
        machine = self.menuBar().addMenu("&Machining")
        simulation = self.menuBar().addMenu("&Simulation")
        gcode = self.menuBar().addMenu("&G-code")
        tools_menu = self.menuBar().addMenu("&Tools")
        help_menu = self.menuBar().addMenu("&Help")
        self.command(file_menu, "new", "&New Project…", self.new_project, QKeySequence.StandardKey.New)
        self.command(file_menu, "open", "&Open Project…", self.open_project, QKeySequence.StandardKey.Open)
        self.command(file_menu, "recover", "Recover Unsaved Project…", self.offer_recovery)
        self.command(file_menu, "save", "&Save", self.save, QKeySequence.StandardKey.Save)
        self.command(file_menu, "save_as", "Save &As…", lambda: self.save(save_as=True), QKeySequence.StandardKey.SaveAs)
        self.command(file_menu, "import", "&Import DXF…", self.import_dxf, icon="open")
        self.command(file_menu, "bitmap", "Import Reference Image…", self.import_image)
        self.command(file_menu, "export", "Export DXF…", self.export_dxf, icon="save")
        self.command(file_menu, "setup", "Job Setup…", self.edit_job, icon="grid")
        self.command(file_menu, "exit", "E&xit", self.close, QKeySequence.StandardKey.Quit)
        self.command(edit, "undo", "Undo", self.undo, QKeySequence.StandardKey.Undo)
        self.command(edit, "redo", "Redo", self.redo, QKeySequence.StandardKey.Redo)
        self.command(edit, "cut", "Cut", lambda: self.copy_lines(cut=True), QKeySequence.StandardKey.Cut)
        self.command(edit, "copy", "Copy", self.copy_lines, QKeySequence.StandardKey.Copy)
        self.command(edit, "paste", "Paste", self.paste_lines, QKeySequence.StandardKey.Paste)
        self.command(edit, "delete", "Delete", self.delete_lines, "Delete")
        self.command(edit, "rename", "Rename…", self.rename_vector, "F2")
        self.command(edit, "duplicate", "Duplicate", self.duplicate_vectors, "Ctrl+D")
        self.command(edit, "select_all", "Select All", self.select_all_vectors, QKeySequence.StandardKey.SelectAll)
        self.command(edit, "deselect_all", "Deselect All", lambda: self.canvas.scene().clearSelection(), "Ctrl+Shift+A")
        self.command(view, "fit", "Zoom Extents", self.canvas.fit_drawing, "F")
        self.command(view, "zoom_in", "Zoom In", lambda: self.canvas.zoom(1.2), "+", "zoom")
        self.command(view, "zoom_out", "Zoom Out", lambda: self.canvas.zoom(1 / 1.2), "-", "zoom")
        self.command(view, "grid", "Show Grid", self.toggle_grid)
        self.actions["grid"].setCheckable(True)
        self.command(view, "selection_color", "Selection Color…", self.choose_selection_color)
        self.command(draw, "select", "Select", lambda: self.navigation(False), "Esc")
        self.command(view, "pan", "Pan", lambda: self.navigation(True))
        names = {"line": "Line", "polyline": "Polyline", "rectangle": "Rectangle", "square": "Square",
                 "move": "Move", "rotate": "Rotate about datum", "scale": "Scale about datum", "offset": "Offset lines"}
        for key, label in names.items():
            self.command(draw if key in ("line", "polyline", "rectangle", "square") else transform,
                         key, label, lambda k=key: self.edit_vectors(k), "L" if key == "line" else None,
                         "rectangle" if key == "square" else None)
        self.command(transform, "mirror", "Mirror across X axis", self.mirror_lines)
        self.command(view, "axes", "Show Axes", self.toggle_axes)
        self.actions["axes"].setCheckable(True)
        self.actions["axes"].setChecked(True)
        for key, name in (("snap", "Snap"), ("orthogonal", "Ortho"), ("object_snap", "Osnap")):
            self.command(tools_menu, key, name, lambda k=key: self.set_mode(k))
            self.actions[key].setCheckable(True)
        self.command(tools_menu, "snap_pitch", "Grid Snap Spacing…", self.set_snap_pitch)
        self.command(tools_menu, "nudge_pitch", "Keyboard Move Increment…", self.set_nudge_pitch)
        self.command(tools_menu, "decimals", "Coordinate Precision…", self.set_decimals)
        self.command(modify, "properties", "Edit Object Properties", lambda: self.show_inspector())
        self.command(modify, "group", "Group Selection", self.group_selection, "Ctrl+G")
        self.command(modify, "ungroup", "Ungroup Selection", self.ungroup_selection, "Ctrl+Shift+G")
        self.command(draw, "texture", "Fill Outline with Vector Texture", lambda: self.edit_vectors("texture"))
        self.command(draw, "fit_text", "Fit Text along Vector", self.fit_selected_text)
        self.command(transform, "distort", "Shear Straight and Bézier Vectors", lambda: self.edit_vectors("distort"))
        self.command(modify, "interactive", "Move by Canvas Points", lambda: self.begin_interaction("move"))
        self.command(modify, "trim", "Trim by Canvas Pick", lambda: self.begin_interaction("trim"))
        self.command(modify, "join", "Join Open Vectors within Tolerance", self.join_with_tolerance)
        self.command(transform, "plates", "Generate Numbered Plates", lambda: self.edit_vectors("plates"))
        self.command(transform, "nest", "Nest Groups in Drawing Sheet", self.nest_selection)
        self.command(modify, "crop", "Crop Reference Image…", self.crop_reference)
        self.command(draw, "text", "Create Text", lambda: self.edit_vectors("text"))
        self.command(draw, "boxed_text", "Text within Bounding Width", lambda: self.edit_vectors("boxed_text"))
        self.command(draw, "space_text", "Text Spacing and Curvature", lambda: self.edit_vectors("space_text"))
        self.command(draw, "vector_text", "Convert Text to Vectors", self.vectorize_text)
        self.command(draw, "trace", "Trace Reference Image…", self.trace_reference)
        self.command(modify, "fit_curves", "Fit Cubics through Selected Vertices", self.fit_chain)
        self.command(transform, "path_array", "Copy along Line or Circle", lambda: self.edit_vectors("path_array"))
        self.command(modify, "fillet", "Fillet or Chamfer", self.treat_corner)
        self.command(modify, "boundary", "Create Rectangular Boundary", self.create_boundary)
        self.command(modify, "extend", "Extend Straight Edges", lambda: self.edit_vectors("extend"))
        self.command(modify, "trim_boundary", "Trim to Boundary", self.trim_boundary)
        for key, label in (("join_straight", "Join with Straight Segment"),
                           ("join_curve", "Join with Smooth Curve"), ("join_move", "Join by Moving Endpoints")):
            self.command(modify, key, label, lambda k=key: self.join_edges(k))
        self.command(modify, "nodes", "Node Editing", self.edit_nodes)
        self.command(dimensions, "dimension", "Linear Dimension", lambda: self.edit_vectors("dimension"))
        self.command(dimensions, "angular_dimension", "Angular Dimension", lambda: self.edit_vectors("angular_dimension"))
        self.command(dimensions, "linked_dimension", "Dimension Selected Edge", lambda: self.dimension_source("linear"))
        self.command(dimensions, "radius_dimension", "Radius of Selected Circle", lambda: self.dimension_source("radius"))
        self.command(dimensions, "diameter_dimension", "Diameter of Selected Circle", lambda: self.dimension_source("diameter"))
        self.command(dimensions, "measure", "Measure Selection", self.measure)
        self.command(tools_menu, "validate", "Validate Selection", self.validate_selection)
        align_menu = transform.addMenu("Alignment")
        for key, name in TOOL_GROUPS["Align Objects"]:
            self.command(align_menu, key, name, lambda k=key: self.align_objects(k))
        self.command(transform, "alignment", "Alignment Commands", lambda: align_menu.exec(self.cursor().pos()))
        for key, name in (("circle", "Circle"), ("ellipse", "Ellipse"), ("arc", "Circular Arc"),
                          ("polygon", "Regular Polygon"), ("star", "Star"), ("spline", "Cubic Bézier"), ("rectangle_size", "Rectangle by Size")):
            self.command(draw, key, name, lambda k=key: self.edit_vectors(k), icon="rectangle" if key == "rectangle_size" else None)
        for key, name in (("array", "Linear Array Copy"), ("polar_array", "Circular Array Copy")):
            self.command(transform, key, name, lambda k=key: self.edit_vectors(k))
        for key, name in (("weld", "Weld"), ("intersect", "Boolean Intersection"), ("subtract", "Boolean Subtraction")):
            self.command(modify, key, name, lambda k=key: self.apply_boolean(k))
        self.command(machine, "show_machine", "Show Machining Workspace", lambda: self.open_workspace(1))
        self.command(simulation, "show_simulation", "Show Simulation Workspace", lambda: self.open_workspace(2))
        self.command(gcode, "show_gcode", "Show G-code Workspace", lambda: self.open_workspace(3))
        self.command(machine, "machine", "Machine Settings…", self.machine_settings, icon="grid")
        self.command(help_menu, "getting_started", "Getting Started", lambda: self.help_text("Getting Started",
                     "Create a project, set the drawing sheet in Job Setup, then select a drawing tool. Save the result as a native project."))
        self.command(help_menu, "manual", "User Manual", lambda: self.help_text("User Manual",
                     "Job Setup controls page size, drawing units, material appearance and the XY datum. "
                     "Job type, Z zero and thickness are drawing settings independent of lathe setup. "
                     "Scale design resizes proportionally about the datum when the page size changes. "
                     "Use the mouse wheel to zoom and F to fit the page and all visible vectors, including off-page geometry. "
                     "Use Select and click a vector boundary, or drag a window on blank space. Shift-click adds to the "
                     "selection and Ctrl-click toggles it. Use the object panel or Properties to make changes, then Apply. "
                     "Draw and edit on either side of the page border. File → Export DXF includes the complete geometry. "
                     "File → Recover Unsaved Project reopens a saved recovery snapshot."))
        self.command(help_menu, "tutorial", "Drawing Tutorial", lambda: self.help_text("Drawing Tutorial",
                     "Choose a vector tool. Click or drag on the sheet to draw, or enter exact dimensions and choose Apply. "
                     "Cancel or Escape discards an unfinished drawing. To resize a rectangle, choose Select and click an edge. "
                     "Rectangle by Size shows its dimensions. Edit and choose Apply, or drag the selection handles. "
                     "Arrow keys move the selection and Undo reverses the last change."))
        self.command(help_menu, "about", "About", self.about)

        self.opening = Opening(self.actions, self.settings.value("reopen", False, type=bool))
        self.opening.open_recent.connect(self.open_recent)
        self.opening.remove_recent.connect(self.remove_recent)
        self.opening.reopen.toggled.connect(lambda enabled: self.settings.setValue("reopen", enabled))
        self.opening.set_recents(self.recents)
        self.stack.addWidget(self.opening)

        self.toolbar = QToolBar("Navigation")
        self.toolbar.setObjectName("navigation")
        self.toolbar.setIconSize(QSize(20, 20))
        self.addToolBar(self.toolbar)
        for key in ("new", "open", "save", "undo", "redo", "select", "pan", "zoom_in", "zoom_out", "fit", "grid"):
            self.toolbar.addAction(self.actions[key])
        self.toolbar.addSeparator()
        self.tabs = QTabBar()
        for name in ("Drawing", "Machining", "Simulation", "G-code"):
            self.tabs.addTab(name)
        self.toolbar.addWidget(self.tabs)
        self.toolbar.addSeparator()
        self.layer_selector = QComboBox()
        self.layer_selector.setMinimumWidth(132)
        self.layer_selector.setAccessibleName("Active layer")
        self.layer_selector.currentTextChanged.connect(self.activate_layer)
        self.toolbar.addWidget(self.layer_selector)
        for key in ("snap", "grid", "orthogonal", "object_snap"):
            button = QToolButton()
            button.setDefaultAction(self.actions[key])
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            self.statusBar().addPermanentWidget(button)
        self.tabs.currentChanged.connect(self.switch_workspace)

        self.tools = ToolPanel(self.actions)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self.select_from_tree)
        self.layers = LayerPanel(self)
        self.command(layer_menu, "add_layer", "Add Layer…", self.layers.add_layer)
        self.command(layer_menu, "layer_panel", "Show Layer Manager", lambda: self.docks[2].show())
        self.inspector = QWidget()
        properties = QFormLayout(self.inspector)
        self.fields = [QLineEdit() for _ in range(8)]
        self.field_labels = [QLabel() for _ in self.fields]
        self.selection_label = QLabel("Select a line to inspect")
        properties.addRow(self.selection_label)
        self.vector_name_label = QLabel("Name")
        self.vector_name = QLineEdit()
        self.vector_name.setReadOnly(True)
        properties.addRow(self.vector_name_label, self.vector_name)
        for label, field in zip(self.field_labels, self.fields):
            properties.addRow(label, field)
        self.style_color = QPushButton("Color…")
        self.style_color.clicked.connect(self.choose_style_color)
        self.style_reset = QPushButton("Inherit appearance from layer")
        self.style_reset.clicked.connect(lambda: self.apply_appearance(Appearance()))
        self.style_line = QComboBox()
        self.style_line.addItem("By Layer", None)
        for name in ("Solid", "Dash", "Dot"):
            self.style_line.addItem(name, name)
        self.style_line.activated.connect(lambda _: self.change_style("style", self.style_line.currentData()))
        self.style_weight = QComboBox()
        self.style_weight.addItem("By Layer", None)
        for weight in WEIGHTS:
            self.style_weight.addItem("Hairline" if weight == 0 else f"{weight/100:.2f} mm", weight)
        self.style_weight.activated.connect(lambda _: self.change_style("weight", self.style_weight.currentData()))
        properties.addRow("Stroke", self.style_line)
        properties.addRow("Lineweight", self.style_weight)
        properties.addRow(self.style_color)
        properties.addRow(self.style_reset)
        self.selection_layer = QComboBox()
        self.selection_layer.activated.connect(lambda _: self.move_to_layer(self.selection_layer.currentText()))
        properties.addRow("Layer", self.selection_layer)
        self.length = QLabel("—")
        properties.addRow("Length", self.length)
        self.apply_properties = QPushButton("Apply endpoints")
        self.apply_properties.clicked.connect(self.update_endpoints)
        properties.addRow(self.apply_properties)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(100)
        self.command_entry = QLineEdit()
        self.command_entry.setPlaceholderText("Line: X1,Y1,X2,Y2 in drawing units")
        self.command_entry.returnPressed.connect(self.run_precision_command)
        commands = QWidget()
        command_layout = QVBoxLayout(commands)
        command_layout.addWidget(self.command_entry)
        command_layout.addWidget(self.log)
        left, right, bottom = (Qt.DockWidgetArea.LeftDockWidgetArea, Qt.DockWidgetArea.RightDockWidgetArea,
                               Qt.DockWidgetArea.BottomDockWidgetArea)
        self.docks = [
            dock(self, "Drawing Tools", "drawingTools", self.tools, left),
            dock(self, "Project", "project", self.tree, right),
            dock(self, "Layer Manager", "layers", self.layers, right),
            dock(self, "Properties", "properties", self.inspector, right),
            dock(self, "Command and Precision", "commands", commands, bottom),
        ]
        self.machining = MachiningPanel(self)
        self.stack.addWidget(self.machining)
        self.simulation = SimulationPanel()
        self.stack.addWidget(self.simulation)
        self.tabs_pages = [self.sheet, self.machining, self.simulation]
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("G-code")
        title.setObjectName("brand")
        layout.addWidget(title)
        detail = QLabel("Machine-ready output is restricted pending machine and controller verification. "
                        "Use Machining or Simulation to inspect offline motion.")
        detail.setWordWrap(True)
        layout.addWidget(detail)
        layout.addStretch()
        self.tabs_pages.append(page)
        self.stack.addWidget(page)
        view.addSeparator()
        for widget in self.docks:
            view.addAction(widget.toggleViewAction())
        self.setup_page = None
        QApplication.clipboard().dataChanged.connect(self.update_actions)
        self.show_opening()

    def command(self, menu, key, name, handler, shortcut=None, icon=None):
        action = QAction(tool_icon(icon or key), name, self)
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.triggered.connect(lambda checked: handler())
        menu.addAction(action)
        self.actions[key] = action

    def help_text(self, title, message):
        QMessageBox.information(self, title, message)

    def set_chrome(self, enabled, restore=False):
        self.toolbar.setVisible(enabled)
        for widget in self.docks:
            widget.setVisible(enabled and widget.objectName() != "commands")
            widget.toggleViewAction().setEnabled(enabled)
        if enabled and restore:
            state = self.settings.value("docks")
            if state:
                self.restoreState(state)
            else:
                self.resizeDocks([self.docks[0], self.docks[1]], [246, 247], Qt.Orientation.Horizontal)
                self.resizeDocks(self.docks[1:4], [155, 110, 225], Qt.Orientation.Vertical)
        if enabled:
            self.toolbar.show()

    def show_opening(self):
        self.stack.setCurrentWidget(self.opening)
        self.set_chrome(False)
        self.setWindowTitle("CNC Lathe CAD/CAM")
        self.update_actions()
        self.statusBar().showMessage("Ready")

    def activate(self, fit=True):
        self.active = True
        self.tabs.setCurrentIndex(0)
        self.stack.setCurrentWidget(self.sheet)
        self.set_chrome(True, restore=True)
        self.refresh(fit)
        if fit:
            QTimer.singleShot(0, self.canvas.fit_drawing)

    def refresh(self, fit=False):
        name = self.path.name.removesuffix(".lathe.json") if self.path else "Untitled"
        self.setWindowTitle(f"{name}{' *' if self.dirty else ''} | CNC Lathe CAD/CAM")
        self.canvas.refresh(self.project.lines, self.project.job, fit, self.project.layers)
        self.actions["grid"].setChecked(self.project.job.grid)
        self.tree.blockSignals(True)
        self.tree.clear()
        root = QTreeWidgetItem(self.tree, [name])
        root.setIcon(0, tool_icon("new"))
        drawing = QTreeWidgetItem(root, ["Drawing"])
        drawing.setIcon(0, tool_icon("rectangle"))
        for layer in self.project.layers:
            branch = QTreeWidgetItem(drawing, [layer.name])
            branch.setIcon(0, tool_icon("open"))
            groups = {}
            for index, entity in enumerate(self.project.lines):
                if entity.layer == layer.name:
                    parent = branch
                    if entity.group:
                        if entity.group not in groups:
                            groups[entity.group] = QTreeWidgetItem(branch, [f"Group {len(groups) + 1}"])
                        parent = groups[entity.group]
                    kind = entity.kind if isinstance(entity, (Bezier, Curve, ReferenceImage, Lettering)) else "Dimension" if isinstance(entity, Dimension) else "Line"
                    item = QTreeWidgetItem(parent, [entity.name or f"{kind} {index + 1}"])
                    item.setData(0, Qt.ItemDataRole.UserRole, index)
                    item.setIcon(0, tool_icon(kind.lower()))
        QTreeWidgetItem(root, ["Mach3 Turn · " + self.project.machine.x_mode])
        root.setExpanded(True)
        drawing.setExpanded(True)
        self.tree.blockSignals(False)
        self.layers.refresh()
        self.layer_selector.blockSignals(True)
        self.layer_selector.clear()
        self.layer_selector.addItems([layer.name for layer in self.project.layers])
        self.layer_selector.setCurrentText(self.project.active_layer)
        self.layer_selector.blockSignals(False)
        self.update_selection([])
        self.unit_label.setText("Millimeters" if self.project.job.units == "mm" else "Inches")
        self.statusBar().showMessage("Ready")
        self.machining.refresh()

    def select_from_tree(self):
        items = self.tree.selectedItems()
        if items:
            index = items[0].data(0, Qt.ItemDataRole.UserRole)
            if index is not None:
                item = self.canvas.items[index]
                if item.isVisible() and (item.flags() & item.GraphicsItemFlag.ItemIsSelectable):
                    self.canvas.scene().clearSelection()
                    item.setSelected(True)

    def activate_layer(self, name):
        if name and name != self.project.active_layer:
            self.change_project(replace(self.project, active_layer=name))

    def change_layer(self, index, updated):
        old = self.project.layers[index]
        layers = self.project.layers[:]
        layers[index] = updated
        entities = [replace(entity, layer=updated.name) if entity.layer == old.name and old.name != updated.name else entity
                    for entity in self.project.lines]
        active = updated.name if old.name == self.project.active_layer else self.project.active_layer
        self.change_project(replace(self.project, layers=layers, lines=entities, active_layer=active))

    def move_to_layer(self, name):
        if name and any(layer.name == name and not layer.locked for layer in self.project.layers):
            self.change_lines([replace(entity, layer=name) if index in self.selection else entity
                               for index, entity in enumerate(self.project.lines)])

    def can_create(self):
        return any(layer.name == self.project.active_layer and layer.visible and not layer.locked
                   for layer in self.project.layers)

    def choose_selection_color(self):
        color = QColorDialog.getColor(self.canvas.selection_color, self, "Vector Selection Color")
        if color.isValid():
            self.canvas.selection_color = color
            self.settings.setValue("selection_color", color.name())
            self.canvas.update_selection_appearance()

    def open_workspace(self, index):
        if self.tabs.currentIndex() != index:
            self.tabs.setCurrentIndex(index)
        else:
            self.switch_workspace(index)

    def switch_workspace(self, index):
        if self.setup_page is not None:
            return
        if not self.active:
            if index == 0:
                self.show_opening()
            else:
                if index == 1:
                    self.machining.load_context(())
                elif index == 2 and self.simulation.state is None:
                    self.simulation.set_paths(self.project.machining, {})
                if index != 2:
                    self.simulation.timer.stop()
                if index != 1:
                    self.machining.timer.stop()
                self.stack.setCurrentWidget(self.tabs_pages[index])
                self.toolbar.show()
            return
        if self.active:
            if index != 0:
                self.close_selection_editor()
                self.close_precision()
            if self.last_workspace == 0 and index != 0:
                self.drawing_dock_state = self.saveState()
                for dock_widget in self.docks:
                    dock_widget.hide()
            if index in (1, 2) and self.last_workspace == 0:
                self.machining.load_context(self.selection)
            if index != 2:
                self.simulation.timer.stop()
            if index != 1:
                self.machining.timer.stop()
            self.stack.setCurrentWidget(self.tabs_pages[index])
            if index == 0:
                self.machining.timer.stop()
                if self.drawing_dock_state is not None:
                    self.restoreState(self.drawing_dock_state)
                    self.drawing_dock_state = None
            self.last_workspace = index
            self.update_actions()

    def show_coordinates(self, x, y):
        factor = self.project.job.display_scale
        self.coordinates.setText(f"X {x * factor:.{self.decimals}f}    Y {y * factor:.{self.decimals}f}")
        if self.canvas.click_drawing and self.precision:
            point = self.constrain_point(x, y)
            self.canvas.snap_point = point if point != (x, y) else None
            self.preview_vectors(point)
            self.canvas.viewport().update()
        elif self.interaction == "move" and self.move_anchor is not None:
            px, py = self.constrain_point(x, y)
            a, b = self.move_anchor
            self.canvas.show_preview([move(self.project.lines[index], px-a, py-b) for index in self.selection])

    def constrain_point(self, x, y):
        if self.object_snap:
            screen = self.canvas.mapFromScene(QPointF(x, -y))
            candidates = []
            for item, entity in zip(self.canvas.items, self.project.lines):
                if item.isVisible():
                    points = [(entity.z1, entity.x1), (entity.z2, entity.x2)]
                    if isinstance(entity, Curve):
                        points.extend((entity.point(entity.start), entity.point(entity.start + entity.sweep/2)))
                    elif isinstance(entity, Bezier):
                        points.append(entity.point(.5))
                    elif isinstance(entity, Line):
                        points.append(((entity.z1+entity.z2)/2, (entity.x1+entity.x2)/2))
                    candidates.extend(((self.canvas.mapFromScene(QPointF(px, -py)) - screen).manhattanLength(), px, py)
                                      for px, py in points)
            for px,py in self.nearby_intersections(x,y):
                distance = (self.canvas.mapFromScene(QPointF(px,-py))-screen).manhattanLength()
                candidates.append((distance,px,py))
            if candidates:
                distance, px, py = min(candidates)
                if distance <= 10:
                    return px, py
        if self.snap:
            factor = self.project.job.display_scale
            spacing = self.snap_pitch or (1 / factor if factor != 1 else 0.125)
            x, y = round(x / spacing) * spacing, round(y / spacing) * spacing
        if self.orthogonal and self.precision and self.precision.points and self.precision.tool in ("line", "polyline"):
            a, b = self.precision.points[-1]
            if abs(x - a) >= abs(y - b):
                y = b
            else:
                x = a
        return x, y

    def nearby_intersections(self, x, y):
        from cnc_lathe.geometry import group_bounds
        from cnc_lathe.region import Boundary, intersections, point, sample

        radius = 10/self.canvas.transform().m11()
        box = QRectF(x-radius,-y-radius,radius*2,radius*2)
        nearby = []
        for item in self.canvas.scene().items(box):
            index = item.data(0)
            if index is None:
                continue
            edge = self.project.lines[index]
            if type(edge) is Line or isinstance(edge,(Curve,Bezier)):
                nearby.append(edge)
        if len(nearby) < 2:
            return []
        left,bottom,right,top = group_bounds(nearby)
        extent = max(right-left,top-bottom)
        accuracy = extent*1e-10
        chord = max(extent*2e-7, radius*1e-5)
        boundaries = [Boundary(edge,sample(edge,chord)) for edge in nearby]
        result = []
        for index,first in enumerate(boundaries):
            for second in boundaries[index+1:]:
                try:
                    roots = intersections(first,second,chord,accuracy)
                except ValueError:
                    continue
                for t,_ in roots:
                    px,py = point(first.edge,t)
                    if abs(px-x) <= radius and abs(py-y) <= radius:
                        result.append((px,py))
        return result

    def set_mode(self, key):
        setattr(self, key, self.actions[key].isChecked())

    def toggle_axes(self):
        self.canvas.show_axes = self.actions["axes"].isChecked()
        self.canvas.viewport().update()

    def set_snap_pitch(self):
        factor = self.project.job.display_scale
        pitch = self.snap_pitch or (1 / factor if factor != 1 else 0.125)
        value, accepted = QInputDialog.getDouble(self, "Grid Snap Spacing", f"Spacing ({self.project.job.units})",
                                                 pitch*factor, .00001, 100000, 5)
        if accepted:
            self.snap_pitch = value/factor
            self.settings.setValue("snap_pitch_inches", self.snap_pitch)

    def set_decimals(self):
        decimals, accepted = QInputDialog.getInt(self, "Coordinate precision", "Decimal places", self.decimals, 0, 9)
        if accepted:
            self.decimals = decimals
            self.settings.setValue("coordinate_decimals", decimals)

    def update_actions(self):
        draw = self.active and self.setup_page is None
        general = self.setup_page is None
        for key, action in self.actions.items():
            action.setEnabled(draw or (general and key in ("new", "open", "import", "exit", "recover", "show_machine", "show_simulation", "show_gcode")) or
                              key in ("getting_started", "manual", "tutorial", "about"))
        for key, enabled in (("undo", self.history), ("redo", self.future), ("paste", self.has_vector_clipboard() and self.can_create())):
            self.actions[key].setEnabled(draw and bool(enabled))
        for key in ("cut", "copy", "delete", "mirror", "move", "rotate", "scale", "offset",
                    "nodes", "properties", "measure", "validate", "array", "polar_array",
                    "weld", "subtract", "intersect", "alignment", "extend", "trim_boundary", "join_straight", "join_curve", "join_move", "fillet", "boundary", "fit_curves", "path_array", *(key for key, _ in TOOL_GROUPS["Align Objects"])):
            self.actions[key].setEnabled(draw and bool(self.selection))
        in_drawing = draw and self.stack.currentWidget() is self.sheet
        for key, enabled in (("cut", self.selection), ("copy", self.selection), ("delete", self.selection),
                             ("paste", self.has_vector_clipboard() and self.can_create()),
                             ("rename", len(self.selection) == 1), ("duplicate", self.selection and self.can_create()),
                             ("select_all", any(self.vector_selectable(item) for item in self.canvas.items)),
                             ("deselect_all", self.selection), ("group", len(self.selection) > 1),
                             ("ungroup", any(self.project.lines[i].group for i in self.selection)),
                             ("properties", self.selection)):
            self.actions[key].setEnabled(in_drawing and bool(enabled))
        reference_selected = len(self.selection) == 1 and isinstance(self.project.lines[self.selection[0]], ReferenceImage)
        self.actions["crop"].setEnabled(draw and reference_selected)
        self.actions["trace"].setEnabled(draw and reference_selected and self.can_create())
        self.actions["bitmap"].setEnabled(draw and self.can_create())
        self.actions["fit_text"].setEnabled(draw and len(self.selection) == 2 and sum(
            isinstance(self.project.lines[index], Lettering) for index in self.selection) == 1)
        self.actions["plates"].setEnabled(draw and self.can_create())
        self.actions["texture"].setEnabled(draw and bool(self.selection) and self.can_create())
        self.actions["trim"].setEnabled(draw and bool(self.project.lines))
        for key in ("join", "nest", "distort", "interactive"):
            self.actions[key].setEnabled(draw and bool(self.selection))
        text_selection = bool(self.selection) and all(isinstance(self.project.lines[index], Lettering) for index in self.selection)
        for key in ("space_text", "vector_text"):
            self.actions[key].setEnabled(draw and text_selection)
        for key in ("text", "boxed_text"):
            self.actions[key].setEnabled(draw and self.can_create())
        can_dimension_circle = (len(self.selection) == 1 and isinstance(self.project.lines[self.selection[0]], Curve)
                                and self.project.lines[self.selection[0]].major == self.project.lines[self.selection[0]].minor)
        for key in ("radius_dimension", "diameter_dimension"):
            self.actions[key].setEnabled(draw and can_dimension_circle and self.can_create())
        self.actions["angular_dimension"].setEnabled(draw and self.can_create())
        self.actions["linked_dimension"].setEnabled(draw and self.can_create() and len(self.selection) == 1 and
                                                   type(self.project.lines[self.selection[0]]) is Line)
        self.actions["group"].setEnabled(in_drawing and len(self.selection) > 1)
        self.actions["ungroup"].setEnabled(in_drawing and any(self.project.lines[index].group for index in self.selection))
        for key in ("line", "polyline", "rectangle", "square", "rectangle_size", "circle", "ellipse", "arc", "polygon", "star", "dimension", "spline"):
            self.actions[key].setEnabled(draw and self.can_create())

    def update_selection(self, indices):
        groups = {self.project.lines[index].group for index in indices} - {None}
        if groups:
            scene = self.canvas.scene()
            scene.blockSignals(True)
            for item, entity in zip(self.canvas.items, self.project.lines):
                if entity.group in groups and item.isVisible() and item.flags() & item.GraphicsItemFlag.ItemIsSelectable:
                    item.setSelected(True)
            indices = sorted(item.data(0) for item in scene.selectedItems())
            scene.blockSignals(False)
        self.selection = indices
        self.canvas.update_selection_appearance()
        self.update_actions()
        single = len(indices) == 1
        entity = self.project.lines[indices[0]] if single else None
        self.vector_name.setText(entity.name if single else "")
        self.vector_name.setVisible(single)
        self.vector_name_label.setVisible(single)
        curve = isinstance(entity, Curve)
        dimension = isinstance(entity, Dimension)
        self.selection_label.setText(entity.kind if isinstance(entity, (Bezier, Curve, ReferenceImage, Lettering)) else "Dimension" if dimension else "Line" if single else
                                     f"{len(indices)} selected" if indices else "Select geometry to inspect")
        factor = self.project.job.display_scale
        labels = ("Center X", "Center Y", "X radius", "Y radius", "Rotation (°)", "Start (°)", "Sweep (°)") if curve else (
            "Start X", "Start Y", "End X", "End Y")
        if isinstance(entity, Bezier):
            labels = ("Start X", "Start Y", "Control 1 X", "Control 1 Y", "Control 2 X", "Control 2 Y", "End X", "End Y")
        if isinstance(entity, ReferenceImage):
            labels = ("Anchor X", "Anchor Y", "Width", "Height", "Rotation (°)")
        if isinstance(entity, Lettering):
            labels = ("Baseline X", "Baseline Y", "Cap height", "Rotation (°)", "Text", "Font family")
        if dimension:
            labels += ("Offset",)
            if entity.mode == "angular":
                labels += ("Vertex X", "Vertex Y")
        values = ()
        if len(indices) > 1:
            labels = ("Bounds X", "Bounds Y", "Width", "Height")
            left, bottom, right, top = group_bounds([self.project.lines[i] for i in indices])
            values = tuple(value*factor for value in (left, bottom, right-left, top-bottom))
        if curve:
            values = (entity.z1 * factor, entity.x1 * factor, entity.major * factor, entity.minor * factor,
                      entity.rotation, entity.start, entity.sweep)
        elif isinstance(entity, ReferenceImage):
            values = (entity.z1*factor, entity.x1*factor, entity.width*factor, entity.height*factor, entity.rotation)
        elif isinstance(entity, Lettering):
            values = (entity.z1*factor, entity.x1*factor, entity.height*factor, entity.rotation, entity.text, entity.family)
        elif isinstance(entity, Bezier):
            values = tuple(value * factor for point in entity.points for value in point)
        elif single:
            coords = (entity.z1, entity.x1, entity.z2, entity.x2)
            if dimension:
                coords += (entity.offset,) + (entity.vertex or ())
            values = tuple(value * factor for value in coords)
        for pos, (label, field) in enumerate(zip(self.field_labels, self.fields)):
            visible = bool(indices) and pos < len(labels)
            label.setVisible(visible)
            field.setVisible(visible)
            field.setText((values[pos] if isinstance(values[pos], str) else f"{values[pos]:.12g}") if visible else "")
            label.setText(labels[pos] if visible else "")
        self.selection_layer.clear()
        self.selection_layer.addItems([layer.name for layer in self.project.layers if not layer.locked])
        if single:
            self.selection_layer.setCurrentText(entity.layer)
        self.selection_layer.setEnabled(bool(indices))
        appearances = [self.project.lines[index].appearance for index in indices]
        for widget in (self.style_color, self.style_reset, self.style_line, self.style_weight):
            widget.setEnabled(bool(indices))
        if appearances:
            color = {value.color for value in appearances}
            if len(color) == 1 and None not in color:
                self.style_color.setStyleSheet(f"border-left: 14px solid {next(iter(color))}")
            else:
                self.style_color.setStyleSheet("")
            for combo, attribute in ((self.style_line, "style"), (self.style_weight, "weight")):
                values = {getattr(value, attribute) for value in appearances}
                combo.setCurrentIndex(combo.findData(next(iter(values))) if len(values) == 1 else -1)
        else:
            self.style_color.setStyleSheet("")
            self.style_line.setCurrentIndex(0)
            self.style_weight.setCurrentIndex(0)
        self.apply_properties.setText("Apply Properties")
        self.apply_properties.setEnabled(bool(indices))
        self.length.setText(f"{math.hypot(entity.z2 - entity.z1, entity.x2 - entity.x1) * factor:.6g} {self.project.job.units}"
                            if single and isinstance(entity, Line) else "—")
        iterator = self.tree.invisibleRootItem()
        self.tree.blockSignals(True)
        if len(indices) == 1:
            drawing = iterator.child(0).child(0) if iterator.childCount() else None
            if drawing:
                for branch_index in range(drawing.childCount()):
                    branch = drawing.child(branch_index)
                    for item_index in range(branch.childCount()):
                        item = branch.child(item_index)
                        if item.data(0, Qt.ItemDataRole.UserRole) == indices[0]:
                            self.tree.setCurrentItem(item)
        elif not indices:
            self.tree.clearSelection()
        self.tree.blockSignals(False)
        if self.precision:
            self.preview_vectors()
        if self.selection_editor and not indices:
            self.close_selection_editor()
        self.canvas.viewport().update()

    def choose_style_color(self):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog

        entity = self.project.lines[self.selection[0]]
        layer = next(layer for layer in self.project.layers if layer.name == entity.layer)
        color = QColorDialog.getColor(QColor(entity.appearance.color or layer.color or self.project.job.vector), self)
        if color.isValid():
            self.change_style("color", color.name())

    def change_style(self, attribute, value):
        self.apply_appearance(lambda appearance: replace(appearance, **{attribute: value}))

    def apply_appearance(self, change):
        selected = set(self.selection)
        self.change_lines([replace(entity, appearance=change(entity.appearance) if callable(change) else change)
                           if index in selected else entity for index, entity in enumerate(self.project.lines)])
        for index in selected:
            self.canvas.items[index].setSelected(True)

    def update_endpoints(self):
        if len(self.selection) > 1:
            self.update_group_bounds()
            return
        if not self.selection:
            return
        old = self.project.lines[self.selection[0]]
        factor = self.project.job.display_scale
        try:
            values = [float(field.text()) / factor for field in self.fields[:4]]
            if isinstance(old, Curve):
                angles = [float(field.text()) for field in self.fields[4:]]
                entity = Curve(*values, *angles, layer=old.layer, group=old.group, appearance=old.appearance, uid=old.uid)
            elif isinstance(old, ReferenceImage):
                entity = replace(old, **dict(zip(("z1", "x1", "width", "height"), values)), rotation=float(self.fields[4].text()))
            elif isinstance(old, Lettering):
                entity = replace(old, z1=values[0], x1=values[1], height=values[2], rotation=float(self.fields[3].text()),
                                 text=self.fields[4].text(), family=self.fields[5].text())
            elif isinstance(old, Bezier):
                entity = Bezier(*(float(field.text()) / factor for field in self.fields), layer=old.layer, group=old.group, appearance=old.appearance)
            elif isinstance(old, Dimension):
                vertex = tuple(float(field.text())/factor for field in self.fields[5:7]) if old.mode == "angular" else None
                entity = Dimension(*values, layer=old.layer, group=old.group, appearance=old.appearance, offset=float(self.fields[4].text()) / factor,
                                   mode=old.mode, vertex=vertex, source_uid=old.source_uid)
            else:
                entity = Line(*values, layer=old.layer, group=old.group, appearance=old.appearance, uid=old.uid)
        except ValueError as error:
            QMessageBox.warning(self, "Invalid geometry", str(error))
            return
        lines = self.project.lines[:]
        index = self.selection[0]
        lines[index] = replace(entity, name=old.name)
        self.change_lines(lines)
        self.canvas.items[index].setSelected(True)

    def update_group_bounds(self):
        indices = self.editable_selection()
        if not indices:
            return
        entities = [self.project.lines[i] for i in indices]
        left, bottom, right, top = group_bounds(entities)
        old_w, old_h = right-left, top-bottom
        try:
            x, y, w, h = [float(field.text())/self.project.job.display_scale for field in self.fields[:4]]
            if not all(math.isfinite(value) for value in (x, y, w, h)) or min(w, h) < 0:
                raise ValueError("Use finite coordinates and nonnegative dimensions.")
            if (old_w == 0) != (w == 0) or (old_h == 0) != (h == 0):
                raise ValueError("Use positive dimensions along each existing span.")
            sx, sy = (w/old_w if old_w else 1), (h/old_h if old_h else 1)
            if not all(type(entity) is Line for entity in entities):
                if old_w and old_h and not math.isclose(sx, sy, rel_tol=1e-9):
                    raise ValueError("Resize this selection proportionally to preserve its curves and annotations.")
                amount = sx if old_w else sy
                self.transform_selected(lambda entity: move(scale(move(entity, -left, -bottom), amount), x, y), True)
                return
        except (ValueError, ArithmeticError) as error:
            QMessageBox.warning(self, "Invalid bounds", str(error))
            return

        def resize(entity):
            return replace(entity, z1=x+(entity.z1-left)*sx, x1=y+(entity.x1-bottom)*sy,
                           z2=x+(entity.z2-left)*sx, x2=y+(entity.x2-bottom)*sy)

        self.transform_selected(resize, True)

    def change_project(self, project):
        if project == self.project:
            return
        self.history.append(self.project)
        self.future.clear()
        self.project = project
        self.dirty = True
        self.queue_autosave()
        self.refresh()

    def change_lines(self, lines):
        self.change_project(replace(self.project, lines=lines))

    def restore_inspected_selection(self, signature):
        if not signature:
            return
        index, group, kind = signature
        if group is not None:
            index = next((i for i, item in enumerate(self.project.lines) if item.group == group), None)
        if index is not None and index < len(self.project.lines):
            entity = self.project.lines[index]
            item = self.canvas.items[index]
            if (group is not None or type(entity) is kind) and item.isVisible() and item.flags() & item.GraphicsItemFlag.ItemIsSelectable:
                item.setSelected(True)
                self.inspect_vector_selection()

    def inspected_signature(self):
        if self.selection_editor and self.selection:
            index = self.selection[0]
            entity = self.project.lines[index]
            return index, entity.group, type(entity)
        return None

    def undo(self):
        if self.history:
            signature = self.inspected_signature()
            self.future.append(self.project)
            self.project = self.history.pop()
            self.dirty = True
            self.queue_autosave()
            self.refresh()
            self.restore_inspected_selection(signature)

    def redo(self):
        if self.future:
            signature = self.inspected_signature()
            self.history.append(self.project)
            self.project = self.future.pop()
            self.dirty = True
            self.queue_autosave()
            self.refresh()
            self.restore_inspected_selection(signature)

    VECTOR_MIME = "application/x-cnc-lathe-vectors+json"

    @staticmethod
    def vector_selectable(item):
        return item.isVisible() and bool(item.flags() & item.GraphicsItemFlag.ItemIsSelectable)

    def select_all_vectors(self):
        scene = self.canvas.scene()
        with_signals = scene.blockSignals(True)
        for item in self.canvas.items:
            if self.vector_selectable(item):
                item.setSelected(True)
        scene.blockSignals(with_signals)
        self.update_selection(sorted(item.data(0) for item in scene.selectedItems()))

    def show_vector_menu(self, position):
        if self.stack.currentWidget() is not self.sheet:
            return
        self.update_actions()
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for group in (("cut", "copy", "paste", "delete"), ("rename", "duplicate"),
                      ("select_all", "deselect_all"), ("group", "ungroup")):
            for key in group:
                menu.addAction(self.actions[key])
            menu.addSeparator()
        layer_menu = menu.addMenu("Move to Layer")
        layer_menu.setEnabled(bool(self.selection) and any(layer.visible and not layer.locked for layer in self.project.layers))
        for layer in self.project.layers:
            action = layer_menu.addAction(layer.name)
            action.setEnabled(layer.visible and not layer.locked)
            action.triggered.connect(lambda checked=False, name=layer.name: self.move_to_layer(name))
        menu.addAction(self.actions["properties"])
        menu.popup(position)

    def rename_vector(self):
        if len(self.selection) != 1:
            return
        index = self.selection[0]
        entity = self.project.lines[index]
        name, accepted = QInputDialog.getText(self, "Rename Vector", "Name", text=entity.name)
        if accepted:
            updated = self.project.lines[:]
            updated[index] = replace(entity, name=name.strip())
            self.change_lines(updated)
            self.canvas.items[index].setSelected(True)

    def has_vector_clipboard(self):
        data = QApplication.clipboard().mimeData()
        return data is not None and data.hasFormat(self.VECTOR_MIME)

    def copy_lines(self, cut=False):
        if not self.selection:
            return
        self.clipboard = [self.project.lines[index] for index in self.selection]
        data = QMimeData()
        layers = {entity.layer for entity in self.clipboard}
        payload = {"vectors": [encode_entity(entity) for entity in self.clipboard],
                   "vector_color": self.project.job.vector,
                   "layers": {layer.name: asdict(layer) for layer in self.project.layers if layer.name in layers}}
        data.setData(self.VECTOR_MIME, json.dumps(payload, allow_nan=False).encode())
        QApplication.clipboard().setMimeData(data)
        self.update_actions()
        if cut:
            self.delete_lines()

    def paste_lines(self):
        if not self.has_vector_clipboard() or not self.can_create():
            return
        data = QApplication.clipboard().mimeData()
        try:
            payload = json.loads(bytes(data.data(self.VECTOR_MIME)))
            entities = [decode_entity(entry) for entry in payload["vectors"]]
            layers = {name: Layer(**layer) for name, layer in payload["layers"].items()}
            self.insert_vector_copies(entities, layers, payload["vector_color"])
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            self.statusBar().showMessage(f"Unable to paste vectors: {error}")

    def duplicate_vectors(self):
        if self.selection and self.can_create():
            self.insert_vector_copies([self.project.lines[index] for index in self.selection],
                                      {layer.name: layer for layer in self.project.layers}, duplicate=True)

    def insert_vector_copies(self, entities, source_layers, source_color=None, duplicate=False):
        from uuid import uuid4

        destination = next(layer for layer in self.project.layers if layer.name == self.project.active_layer)
        groups = {entity.group for entity in entities} - {None}
        remap = {group: uuid4().hex for group in groups}
        identifiers = {entity.uid: uuid4().hex for entity in entities if getattr(entity, "uid", None)}
        copied = []
        for entity in entities:
            source = source_layers[entity.layer]
            appearance = entity.appearance
            if not duplicate:
                color = source.color or source_color
                target_color = destination.color or self.project.job.vector
                appearance = Appearance(
                    appearance.color if appearance.color is not None or color == target_color else color,
                    appearance.style if appearance.style is not None or source.style == destination.style else source.style,
                    appearance.weight if appearance.weight is not None or source.weight == destination.weight else source.weight,
                )
            attributes = {"layer": entity.layer if duplicate else destination.name,
                          "group": remap.get(entity.group), "appearance": appearance}
            if hasattr(entity, "uid"):
                attributes["uid"] = identifiers.get(entity.uid)
            if isinstance(entity, Dimension):
                attributes["source_uid"] = identifiers.get(entity.source_uid)
            if duplicate:
                entity = move(entity, .1, .1)
            copied.append(replace(entity, **attributes))
        start = len(self.project.lines)
        self.change_lines(self.project.lines + copied)
        for item in self.canvas.items[start:]:
            item.setSelected(True)

    def delete_lines(self):
        self.change_lines([line for index, line in enumerate(self.project.lines) if index not in self.selection])

    def mirror_lines(self):
        self.change_lines([mirror(entity) if index in self.selection else entity
                           for index, entity in enumerate(self.project.lines)])

    def align_objects(self, command):
        entities = [self.project.lines[index] for index in self.selection]
        job = self.project.job
        output = aligned(entities, command, (*job.sheet, job.width, job.height))
        lines = self.project.lines[:]
        for index, entity in zip(self.selection, output):
            lines[index] = entity
        self.change_lines(lines)

    def dimension_source(self, mode):
        from uuid import uuid4

        index = self.selection[0]
        source = self.project.lines[index]
        uid = source.uid or uuid4().hex
        lines = self.project.lines[:]
        lines[index] = replace(source, uid=uid)
        if mode == "linear":
            end = (source.z2, source.x2)
        else:
            end = source.point(source.start+source.sweep/2)
        annotation = Dimension(source.z1, source.x1, *end, layer=self.project.active_layer,
                               mode=mode, source_uid=uid)
        self.change_lines(lines + [annotation])

    def fit_selected_text(self):
        entities = [self.project.lines[index] for index in self.selection]
        text = next(entity for entity in entities if isinstance(entity, Lettering))
        guide = next(entity for entity in entities if entity is not text)
        try:
            fitted = fit_lettering(text, guide)
        except ValueError as error:
            QMessageBox.warning(self, "Fit Text", str(error))
            return
        self.change_lines([fitted if entity is text else entity for entity in self.project.lines])

    def join_with_tolerance(self):
        units = self.project.job.display_scale
        value, accepted = QInputDialog.getDouble(self, "Join Open Vectors", "Maximum endpoint gap",
                                                 .005 * units, 0, 100, 6)
        if not accepted:
            return
        try:
            result = join_open_edges([self.project.lines[index] for index in self.selection], value / units)
        except ValueError as error:
            QMessageBox.warning(self, "Join Open Vectors", str(error))
            return
        self.replace_selection(result)

    def nest_selection(self):
        job = self.project.job
        value, accepted = QInputDialog.getDouble(self, "Nest on Drawing Sheet", "Clearance between group bounds",
                                                 .125 * job.display_scale, 0, 100, 6)
        if not accepted:
            return
        try:
            result = nest_rectangular([self.project.lines[index] for index in self.selection],
                                      (*job.sheet, job.width, job.height), value/job.display_scale)
        except ValueError as error:
            QMessageBox.warning(self, "Geometry Nesting", str(error))
            return
        self.replace_selection(result)

    def begin_interaction(self, mode):
        self.navigation(False)
        self.interaction = mode
        self.canvas.click_drawing = True
        self.statusBar().showMessage("Pick a reference point, then the destination." if mode == "move"
                                     else "Pick the intersecting straight or curved span to remove.")

    def run_interaction(self, x, y):
        if self.interaction == "move":
            x, y = self.constrain_point(x, y)
            if self.move_anchor is None:
                self.move_anchor = (x, y)
                return
            a, b = self.move_anchor
            selected = set(self.selection)
            self.navigation(False)
            self.change_lines([move(entity, x-a, y-b) if i in selected else entity
                               for i, entity in enumerate(self.project.lines)])
        elif self.interaction == "trim":
            radius = 6 / self.canvas.transform().m11()
            candidates = self.canvas.scene().items(QRectF(x-radius, -y-radius, radius*2, radius*2))
            target = next((item for item in candidates if item.data(0) is not None and
                           item.flags() & item.GraphicsItemFlag.ItemIsSelectable and
                           (type(self.project.lines[item.data(0)]) is Line or isinstance(self.project.lines[item.data(0)], (Curve,Bezier)))), None)
            if target is None:
                self.statusBar().showMessage("Pick an unlocked straight or curved edge between intersections.")
                return
            index = target.data(0)
            try:
                result = trim_at(self.project.lines[index],
                                 [entity for entity, item in zip(self.project.lines, self.canvas.items) if item.isVisible()], x, y)
            except ValueError as error:
                self.statusBar().showMessage(str(error))
                return
            lines = self.project.lines[:]
            lines[index:index+1] = result
            self.change_lines(lines)

    def vectorize_text(self):
        from PySide6.QtGui import QFontDatabase

        letters = [self.project.lines[index] for index in self.selection]
        missing = [item for item in letters if not font_available(item.family)
                   or (item.style_name and item.style_name not in QFontDatabase.styles(item.family))]
        if missing:
            self.statusBar().showMessage("Choose an installed font and style before converting text to outlines.", 8000)
            return
        entities = [edge for item in letters for edge in outlined(item)]
        if entities:
            self.replace_selection(entities)

    def import_image(self):
        from PySide6.QtGui import QImageReader

        if not self.can_create():
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Import Reference Image", self.recent_directory(),
                                                 "Images (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if not filename:
            return
        reader = QImageReader(filename)
        reader.setAutoTransform(True)
        size = reader.size()
        if not size.isValid() or size.width()*size.height() > 16_000_000:
            QMessageBox.warning(self, "Import Image", "Choose a readable image containing at most 16 million pixels.")
            return
        image = reader.read()
        if image.isNull():
            QMessageBox.warning(self, "Import Image", reader.errorString())
            return
        left, bottom = self.project.job.sheet
        width = min(self.project.job.width / 2, self.project.job.height / 2 * image.width()/image.height())
        height = width * image.height()/image.width()
        try:
            reference = ReferenceImage(left, bottom + self.project.job.height, width, height,
                                       image_to_png(image), layer=self.project.active_layer)
        except ValueError as error:
            QMessageBox.warning(self, "Import Image", str(error))
            return
        self.change_lines(self.project.lines + [reference])

    def crop_reference(self):
        index = self.selection[0]
        entity = self.project.lines[index]
        image = load_image(entity)
        spec, accepted = QInputDialog.getText(self, "Crop Reference Image",
                                              "Left, top, width, height (source pixels)",
                                              text=f"0, 0, {image.width()}, {image.height()}")
        if not accepted:
            return
        try:
            result = crop_image(entity, *(int(value.strip()) for value in spec.split(",")))
        except (TypeError, ValueError) as error:
            QMessageBox.warning(self, "Crop Image", str(error))
            return
        lines = self.project.lines[:]
        lines[index] = result
        self.change_lines(lines)

    def trace_reference(self):
        threshold, accepted = QInputDialog.getInt(self, "Trace Reference Image", "Dark-silhouette threshold", 128, 1, 255)
        if not accepted:
            return
        try:
            result = trace_image(self.project.lines[self.selection[0]], threshold)
        except ValueError as error:
            QMessageBox.warning(self, "Trace Image", str(error))
            return
        self.change_lines(self.project.lines + [replace(edge, layer=self.project.active_layer) for edge in result])

    def fit_chain(self):
        try:
            fitted = fit_open_chain([self.project.lines[index] for index in self.selection])
        except ValueError as error:
            QMessageBox.warning(self, "Fit Curves", str(error))
            return
        self.replace_selection(fitted)

    def group_selection(self):
        from uuid import uuid4

        group = uuid4().hex
        selected = set(self.selection)
        self.change_lines([replace(entity, group=group) if index in selected else entity
                           for index, entity in enumerate(self.project.lines)])

    def ungroup_selection(self):
        selected = set(self.selection)
        self.change_lines([replace(entity, group=None) if index in selected else entity
                           for index, entity in enumerate(self.project.lines)])

    def treat_corner(self):
        if len(self.selection) != 2:
            QMessageBox.information(self, "Corner Treatment", "Select two intersecting straight edges.")
            return
        method, accepted = QInputDialog.getItem(self, "Corner Treatment", "Type", ["Fillet", "Chamfer"], 0, False)
        if not accepted:
            return
        units = self.project.job.display_scale
        size, accepted = QInputDialog.getDouble(self, method, "Radius" if method == "Fillet" else "Setback",
                                                .125 * units, 0.000001, 100000, 6)
        if not accepted:
            return
        try:
            result = corner(*(self.project.lines[index] for index in self.selection), size / units, method == "Chamfer")
        except ValueError as error:
            QMessageBox.warning(self, "Corner Treatment", str(error))
            return
        self.replace_selection(result)

    def create_boundary(self):
        if not self.can_create():
            self.statusBar().showMessage("Choose an unlocked, visible drawing layer.", 5000)
            return
        try:
            edges = bounding_outline([self.project.lines[index] for index in self.selection], self.project.active_layer)
        except ValueError as error:
            QMessageBox.warning(self, "Create Boundary", str(error))
            return
        self.change_lines(self.project.lines + edges)

    def join_edges(self, method):
        count = len(self.selection)
        if count not in (1, 2) or (method == "join_move" and count != 2):
            QMessageBox.information(self, "Join Edges", "Select two open vectors to join or one to close with a connector.")
            return
        first = self.project.lines[self.selection[0]]
        second = self.project.lines[self.selection[1]] if count == 2 else None
        try:
            result = join_pair(first, second, method)
        except ValueError as error:
            QMessageBox.warning(self, "Join Edges", str(error))
            return
        self.replace_selection(result)

    def trim_boundary(self):
        try:
            result = trim_to_boundary([self.project.lines[index] for index in self.selection])
        except ValueError as error:
            QMessageBox.warning(self, "Trim to Boundary", str(error))
            return
        self.replace_selection(result)

    def replace_selection(self, entities):
        selected = set(self.selection)
        self.change_lines([entity for index, entity in enumerate(self.project.lines) if index not in selected] + entities)

    def apply_boolean(self, command):
        try:
            result = boolean([self.project.lines[index] for index in self.selection], command)
        except ValueError as error:
            QMessageBox.warning(self, "Boolean operation", str(error))
            return
        self.change_lines([entity for index, entity in enumerate(self.project.lines) if index not in self.selection] + result)

    def measure(self):
        lengths = [entity_length(self.project.lines[index]) for index in self.selection]
        length = sum(value for value in lengths if value is not None)
        self.log.appendPlainText(f"Selected length: {length * self.project.job.display_scale:.8g} {self.project.job.units}")
        if None in lengths:
            self.log.appendPlainText("Images and editable text are excluded from length measurements.")
        self.docks[-1].show()

    def validate_selection(self):
        report = validate_geometry([self.project.lines[index] for index in self.selection])
        self.log.appendPlainText(
            f"{report['duplicates']} duplicate vectors; {report['open_ends']} straight-chain ends; "
            f"{report['branch_points']} junctions; {report['crossings']} straight crossings; "
            f"{report['overlaps']} straight overlaps."
        )
        if report["nonstraight"]:
            self.log.appendPlainText("Curves and annotations are excluded from the straight-edge topology checks.")
        self.docks[-1].show()

    def edit_nodes(self):
        self.navigation(False)
        self.canvas.edit_nodes = True
        self.show_inspector()
        self.statusBar().showMessage("Node editing · drag a selected vertex or curve control")

    def move_node(self, index, endpoint, x, y):
        x, y = self.constrain_point(x, y)
        current = self.project.lines[index]
        try:
            update = edit_node(current, endpoint, x, y)
        except ValueError as error:
            self.statusBar().showMessage(str(error))
            return
        updated = self.project.lines[:]
        updated[index] = update
        inspect = self.selection_editor is not None
        self.change_lines(updated)
        self.canvas.items[index].setSelected(True)
        if inspect:
            self.inspect_vector_selection()

    def show_inspector(self):
        self.docks[3].show()
        if len(self.selection) == 1:
            self.fields[0].setFocus()

    def run_precision_command(self):
        if not self.can_create():
            self.log.appendPlainText("Choose an unlocked, visible drawing layer.")
            return
        try:
            factor = self.project.job.display_scale
            entity = Line(*(float(value) / factor for value in self.command_entry.text().split(",")),
                          layer=self.project.active_layer)
        except (TypeError, ValueError) as error:
            self.log.appendPlainText(f"Invalid coordinate entry: {error}")
            return
        self.change_lines(self.project.lines + [entity])
        self.command_entry.clear()

    def toggle_grid(self):
        job = replace(self.project.job, grid=self.actions["grid"].isChecked())
        self.change_project(replace(self.project, job=job))

    def navigation(self, pan):
        self.close_selection_editor()
        self.close_precision()
        self.canvas.edit_nodes = False
        mode = Canvas.DragMode.ScrollHandDrag if pan else Canvas.DragMode.RubberBandDrag
        self.canvas.setDragMode(mode)
        if pan:
            self.canvas.extend_pan_area()
        self.statusBar().showMessage("Pan" if pan else "Select")

    def edit_vectors(self, key):
        self.tabs.setCurrentIndex(0)
        self.close_selection_editor()
        self.close_precision()
        self.canvas.edit_nodes = False
        self.canvas.setDragMode(Canvas.DragMode.RubberBandDrag)
        editor = Precision(key, self.actions[key].text(), self.project.job.display_scale)
        self.precision = editor
        self.docks[0].show()
        self.tools.set_precision(editor)
        editor.changed.connect(self.preview_vectors)
        editor.apply.connect(self.apply_vectors)
        editor.cancel.connect(self.close_precision)
        self.preview_vectors()
        if self.canvas.click_drawing:
            self.canvas.setFocus()

    def close_selection_editor(self):
        if self.selection_editor is not None:
            self.selection_editor = None
            if self.precision is None:
                self.tools.set_precision(None)

    def inspect_vector_selection(self):
        if self.precision is not None or not self.active or self.tabs.currentIndex() != 0:
            return
        self.close_selection_editor()
        indices = self.editable_selection()
        if not indices:
            return
        entities = [self.project.lines[i] for i in indices]
        result = vector_parameters(entities, self.project.job.display_scale)
        if result is None:
            self.docks[3].show()
            return
        key, values, corners = result
        title = "Rectangle by Size" if key == "rectangle_size" else entities[0].kind if key == "edit_curve" else self.actions[key].text()
        editor = Precision(key, title, self.project.job.display_scale)
        if hasattr(editor, "graphical"):
            editor.graphical.setChecked(False)
            editor.graphical.hide()
        editor.set_coordinates(values)
        if isinstance(entities[0], Lettering):
            editor.set_font_style(entities[0].style_name)
            editor.refresh_font_sample()
        if corners:
            kind, radius = corners
            editor.rectangle_corner.setCurrentText(kind)
            editor.rectangle_size.setText(f"{radius:.15g}")
        editor.parameters_changed = False
        editor.message.setText("Edit the selected geometry, then choose Apply.")
        editor.apply.connect(lambda: self.apply_vector_edit(editor, tuple(indices)))
        editor.cancel.connect(self.close_selection_editor)
        self.selection_editor = editor
        self.docks[0].show()
        self.tools.set_precision(editor)

    def apply_vector_edit(self, editor, indices):
        if editor is not self.selection_editor or tuple(self.editable_selection()) != indices:
            return
        if not editor.parameters_changed:
            return
        old = [self.project.lines[i] for i in indices]
        try:
            output = editor.output(old)
            if isinstance(old[0], Lettering):
                properties = ("z1", "x1", "text", "height", "family", "rotation", "width_limit", "height_limit", "style_name")
                output[0] = replace(old[0], **{name: getattr(output[0], name) for name in properties})
            if isinstance(old[0], Curve) and editor.tool in ("circle", "ellipse"):
                output[0] = replace(output[0], start=old[0].start, sweep=old[0].sweep,
                                    rotation=old[0].rotation if editor.tool == "circle" else output[0].rotation)
            edited = []
            for pos, entity in enumerate(output):
                base = old[pos] if len(old) == len(output) else old[0]
                attributes = {"layer": base.layer, "group": base.group, "appearance": base.appearance, "name": base.name}
                if hasattr(entity, "uid") and type(entity) is type(base) and len(old) == len(output):
                    attributes["uid"] = base.uid
                edited.append(replace(entity, **attributes))
        except (ValueError, ArithmeticError) as error:
            editor.message.setText(str(error))
            return
        lines = self.project.lines[:]
        if len(indices) == len(edited):
            for index, item in zip(indices, edited):
                lines[index] = item
            anchor = indices[0]
        else:
            selected = set(indices)
            anchor = min(indices)
            lines = [item for index, item in enumerate(lines) if index not in selected]
            lines[anchor:anchor] = edited
        self.change_lines(lines)
        self.canvas.items[anchor].setSelected(True)
        self.inspect_vector_selection()

    def set_nudge_pitch(self):
        factor = self.project.job.display_scale
        value, accepted = QInputDialog.getDouble(
            self, "Keyboard Move Increment", f"Increment ({self.project.job.units})",
            self.nudge_inches*factor, .000001, 10000, 6)
        if accepted:
            self.nudge_inches = value/factor
            self.settings.setValue("nudge_inches", self.nudge_inches)

    def editable_selection(self):
        locked = {layer.name for layer in self.project.layers if layer.locked or not layer.visible}
        return [index for index in self.selection if self.project.lines[index].layer not in locked]

    def transform_selected(self, operation, commit, repeat=False):
        indices = self.editable_selection()
        if not indices:
            return
        try:
            output = [operation(self.project.lines[index]) for index in indices]
        except (ValueError, ArithmeticError) as error:
            self.statusBar().showMessage(str(error))
            self.canvas.show_preview([])
            return
        if not commit:
            self.canvas.show_preview(output)
            left, bottom, right, top = group_bounds(output)
            factor = self.project.job.display_scale
            self.canvas.preview_label = f"{(right-left)*factor:.5g} × {(top-bottom)*factor:.5g} {self.project.job.units}"
            self.statusBar().showMessage(f"X {left*factor:.6g}   Y {bottom*factor:.6g}   {self.canvas.preview_label}")
            self.canvas.viewport().update()
            return
        self.canvas.preview_label = ""
        self.canvas.show_preview([])
        lines = self.project.lines[:]
        for index, entity in zip(indices, output):
            lines[index] = entity
        prior = len(self.history)
        inspect = self.selection_editor is not None
        self.change_lines(lines)
        if repeat and prior and len(self.history) > prior:
            self.history.pop()
        for index in indices:
            self.canvas.items[index].setSelected(True)
        if inspect:
            self.inspect_vector_selection()

    def nudge_selected(self, dx, dy, modifiers, repeat):
        amount = self.nudge_inches
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            amount *= 10
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            amount /= 10
        self.transform_selected(lambda entity: move(entity, dx*amount, dy*amount), True, repeat)

    def drag_selection_handle(self, handle, point, commit):
        (x, y), anchor = handle
        px, py = self.constrain_point(*point)
        if anchor is None:
            self.transform_selected(lambda entity: move(entity, px-x, py-y), commit)
            return
        ax, ay = anchor
        vx, vy = x-ax, y-ay
        length_squared = vx*vx+vy*vy
        factor = ((px-ax)*vx+(py-ay)*vy)/length_squared if length_squared else 0
        if factor > 1e-8:
            self.transform_selected(lambda entity: move(scale(move(entity, -ax, -ay), factor), ax, ay), commit)
        else:
            self.canvas.show_preview([])

    def finish_canvas_drawing(self):
        if self.precision is not None and self.precision.tool == "polyline" and len(self.precision.points) >= 2:
            self.apply_vectors()

    def pick_point(self, x, y):
        if self.interaction is not None:
            self.run_interaction(x, y)
        elif self.precision is not None:
            if self.precision.pick(*self.constrain_point(x, y)):
                self.apply_vectors()

    def preview_vectors(self, cursor=None):
        editor = self.precision
        mode = getattr(editor, "graphical", None)
        self.canvas.click_drawing = bool(mode and mode.isChecked())
        try:
            preview = editor.output([self.project.lines[index] for index in self.selection], cursor)
        except (ValueError, ArithmeticError) as error:
            editor.message.setText(str(error))
            preview = []
        else:
            if self.canvas.click_drawing:
                text = ("Click or drag on the canvas. Enter values below for precision." if not editor.points else
                        "Click the next point. Press Enter or double-click to finish." if editor.tool == "polyline" else
                        "Click the next point on the canvas.")
                editor.message.setText(text)
            else:
                editor.message.setText(f"{len(preview)} ready")
        if mode and not editor.parameters_changed and not editor.points:
            preview = []
        self.canvas.preview_label = editor.dimensions(preview) if cursor is not None and editor.points and preview else ""
        self.canvas.show_preview(preview)

    def apply_vectors(self):
        editor = self.precision
        try:
            output = editor.output([self.project.lines[index] for index in self.selection])
        except (ValueError, ArithmeticError) as error:
            editor.message.setText(str(error))
            return
        lines = self.project.lines[:]
        if editor.tool in ("move", "rotate", "scale", "extend", "space_text", "distort"):
            for index, line in zip(self.selection, output):
                lines[index] = line
        else:
            if not self.can_create():
                editor.message.setText("Choose an unlocked, visible drawing layer.")
                return
            from uuid import uuid4

            grouped = {"polyline", "rectangle", "rectangle_size", "square", "polygon", "star"}
            group = uuid4().hex if editor.tool in grouped else None
            for entity in output:
                attributes = {"layer": self.project.active_layer, "group": group}
                if hasattr(entity, "uid"):
                    attributes["uid"] = None
                if isinstance(entity, Dimension):
                    attributes["source_uid"] = None
                lines.append(replace(entity, **attributes))
        self.log.appendPlainText(f"{self.actions[editor.tool].text()} · {len(output)} segment(s)")
        self.close_precision()
        self.change_lines(lines)

    def close_precision(self):
        self.interaction = None
        self.move_anchor = None
        self.precision = None
        self.canvas.click_drawing = False
        self.canvas.draw_press = None
        self.canvas.preview_label = ""
        self.canvas.snap_point = None
        self.canvas.show_preview([])
        self.tools.set_precision(None)

    def queue_autosave(self):
        if not self.recovery_timer.isActive():
            self.recovery_timer.start()

    def autosave(self):
        if self.active and self.dirty:
            try:
                self.recovery.write(self.project)
            except (OSError, ValueError) as error:
                self.statusBar().showMessage(f"Autosave failed: {error}", 8000)
                self.queue_autosave()

    def clear_autosave(self):
        self.recovery_timer.stop()
        try:
            self.recovery.clear()
        except OSError as error:
            self.statusBar().showMessage(f"Could not remove the recovery snapshot: {error}", 8000)

    def offer_recovery(self, startup=False):
        from datetime import datetime

        try:
            candidates = list(self.recovery.available())
            labels = [f"{datetime.fromtimestamp(path.stat().st_mtime):%Y-%m-%d %H:%M:%S}  ·  {path.name[:8]}"
                      for path in candidates]
        except OSError as error:
            self.statusBar().showMessage(f"Could not check recovery snapshots: {error}", 8000)
            return False
        if not candidates:
            if not startup:
                self.statusBar().showMessage("No recovery snapshots are available.", 5000)
            return False
        label, accepted = QInputDialog.getItem(self, "Recover Unsaved Project", "Recover as an unsaved copy",
                                               labels, 0, False)
        if not accepted or not self.confirm_close():
            return False
        try:
            project = self.recovery.restore(candidates[labels.index(label)])
        except (OSError, ValueError, TypeError, KeyError) as error:
            QMessageBox.warning(self, "Recovery failed", str(error))
            return False
        self.recovery_timer.stop()
        self.close_precision()
        self.project, self.path, self.dirty = project, None, True
        self.history.clear()
        self.future.clear()
        self.activate()
        return True

    def confirm_close(self):
        if not self.dirty:
            return True
        choice = QMessageBox.question(
            self, "Unsaved project", "Save your changes?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard |
            QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        return choice == QMessageBox.StandardButton.Discard or (
            choice == QMessageBox.StandardButton.Save and self.save()
        )

    def default_job(self):
        try:
            return Job(**json.loads(self.settings.value("default_job", "{}")))
        except (TypeError, ValueError):
            return Job()

    def new_project(self):
        if self.confirm_close():
            self.open_setup(self.default_job(), [], new=True)

    def edit_job(self):
        self.open_setup(self.project.job, self.project.lines, new=False, layers=self.project.layers)

    def open_setup(self, job, lines, new, layers=None):
        if self.active:
            self.settings.setValue("docks", self.drawing_dock_state or self.saveState())
        self.close_precision()
        setup = JobSetup(job, lines, layers or ())
        previous = self.stack.currentWidget()
        self.setup_page = setup
        self.stack.addWidget(setup)
        self.stack.setCurrentWidget(setup)
        self.set_chrome(False)
        self.update_actions()

        def finish():
            self.setup_page = None
            self.stack.setCurrentWidget(previous)
            self.stack.removeWidget(setup)
            setup.deleteLater()
            if self.active:
                self.set_chrome(True, restore=True)
            elif previous in self.tabs_pages[1:]:
                self.toolbar.show()
            self.update_actions()

        def accept(result, use_default):
            finish()
            if use_default:
                self.settings.setValue("default_job", json.dumps(asdict(result)))
            if new:
                self.clear_autosave()
                self.project = Project(lines=list(design_for_job(lines, job, result)), job=result, layers=layers or [Layer()],
                                       active_layer=layers[0].name if layers else "Drawing")
                self.path, self.dirty = None, True
                self.queue_autosave()
                self.history.clear()
                self.future.clear()
                self.activate()
            elif self.project.job != result:
                self.change_project(replace(self.project, job=result, lines=design_for_job(self.project.lines, job, result)))
                if not self.canvas.viewport().rect().contains(self.canvas.mapFromScene(0, 0)):
                    self.canvas.fit_drawing()

        setup.accepted.connect(accept)
        setup.cancelled.connect(finish)

    def recent_directory(self):
        return self.settings.value("directory", str(Path.home()))

    def open_project(self):
        if self.confirm_close():
            filename, _ = QFileDialog.getOpenFileName(self, "Open Project", self.recent_directory(),
                                                      "Lathe projects (*.lathe.json)")
            if filename:
                self.load_path(Path(filename))

    def open_recent(self, filename):
        if self.confirm_close():
            self.load_path(Path(filename))

    def remove_recent(self, filename):
        self.recents = [value for value in self.recents if value != filename]
        self.settings.setValue("recent", self.recents)
        self.opening.set_recents(self.recents)

    def remember(self, path):
        path = path.resolve()
        self.recents = [str(path)] + [entry for entry in self.recents if entry != str(path)]
        self.recents = self.recents[:15]
        self.settings.setValue("recent", self.recents)
        self.settings.setValue("directory", str(path.parent))
        self.opening.set_recents(self.recents)

    def load_path(self, path):
        try:
            project = Project.load(path)
        except (OSError, ValueError, KeyError, TypeError) as error:
            QMessageBox.warning(self, "Could not open project", str(error))
            return False
        self.close_precision()
        self.clear_autosave()
        self.project, self.path, self.dirty = project, path, False
        self.history.clear()
        self.future.clear()
        self.remember(path)
        self.activate()
        saved = self.settings.value("viewport/" + self.viewport_key())
        if isinstance(saved, list) and len(saved) == 3:
            QTimer.singleShot(0, lambda: self.restore_viewport(saved))
        return True

    def viewport_key(self):
        from hashlib import sha256

        return sha256(str(self.path.resolve()).encode("utf-8")).hexdigest()

    def restore_viewport(self, values):
        scale, x, y = map(float, values)
        if math.isfinite(scale) and 0 < scale < 100000 and math.isfinite(x) and math.isfinite(y):
            self.canvas.setTransform(QTransform.fromScale(scale, scale))
            self.canvas.centerOn(x, y)
            self.canvas.viewport_changed.emit()

    def save(self, save_as=False):
        path = self.path
        if save_as or path is None:
            filename, _ = QFileDialog.getSaveFileName(self, "Save Project", self.recent_directory(), "Lathe projects (*.lathe.json)")
            if not filename:
                return False
            path = Path(filename if filename.lower().endswith(".lathe.json") else filename + ".lathe.json")
        try:
            self.project.save(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Could not save project", str(error))
            return False
        self.path, self.dirty = path, False
        self.clear_autosave()
        self.remember(path)
        self.refresh()
        return True

    def import_dxf(self):
        from ezdxf import DXFError

        from cnc_lathe.dxf import merge_layers, read_drawing

        filename, _ = QFileDialog.getOpenFileName(self, "Import DXF", self.recent_directory(), "DXF drawings (*.dxf)")
        if not filename:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("DXF Import Options")
        form = QFormLayout(dialog)
        inches = QCheckBox("Assume inches when drawing units are unspecified")
        flip = QCheckBox("Flip drawing Y on import")
        form.addRow(inches)
        form.addRow(flip)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if not dialog.exec():
            return
        try:
            lines, imported_layers = read_drawing(Path(filename), assume_inches=inches.isChecked(), flip_y=flip.isChecked())
        except (OSError, ValueError, DXFError) as error:
            QMessageBox.warning(self, "Could not import DXF", str(error))
            return
        if not lines:
            QMessageBox.information(self, "Import DXF", "The drawing contains no supported lines.")
            return
        self.settings.setValue("directory", str(Path(filename).resolve().parent))
        if self.active:
            self.change_project(merge_layers(self.project, lines, imported_layers))
        else:
            self.open_setup(self.default_job(), lines, new=True, layers=imported_layers)

    def export_dxf(self):
        from cnc_lathe.dxf import write_lines

        filename, _ = QFileDialog.getSaveFileName(self, "Export DXF", self.recent_directory(), "DXF drawings (*.dxf)")
        if not filename:
            return
        path = Path(filename if filename.lower().endswith(".dxf") else filename + ".dxf")
        try:
            write_lines(path, self.project.lines, self.project.layers)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Could not export DXF", str(error))

    def machine_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Mach3 Turn Settings")
        form = QFormLayout(dialog)
        modes = QComboBox()
        for mode in ("unconfirmed", "radius", "diameter"):
            modes.addItem(mode.capitalize(), mode)
        modes.setCurrentIndex(modes.findData(self.project.machine.x_mode))
        form.addRow("Controller X programming", modes)
        axis = QComboBox()
        for label, key in (("Unconfirmed", "unconfirmed"), ("CAD X → lathe Z", "x"), ("CAD Y → lathe Z", "y")):
            axis.addItem(label, key)
        axis.setCurrentIndex(axis.findData(self.project.machine.axial_axis))
        form.addRow("Axial mapping", axis)
        reverse_axial = QCheckBox("Reverse lathe Z")
        reverse_radial = QCheckBox("Reverse lathe X")
        reverse_axial.setChecked(self.project.machine.axial_sign < 0)
        reverse_radial.setChecked(self.project.machine.radial_sign < 0)
        form.addRow(reverse_axial)
        form.addRow(reverse_radial)
        setup = Inputs(form, self.project.machining.setup, SETUP_FIELDS)
        form.addRow(QLabel("X/Z · inches · external turning · manual spindle and tool changes"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            machine = Machine(modes.currentData(), axis.currentData(),
                              -1 if reverse_axial.isChecked() else 1, -1 if reverse_radial.isChecked() else 1)
            try:
                result = setup.result()
                if result.z_min >= result.z_max or result.x_min >= result.x_max or result.clearance <= 0:
                    raise ValueError("Travel limits must increase and clearance must be positive.")
                if result.confirmed and "unconfirmed" in (machine.axial_axis, machine.x_mode):
                    raise ValueError("Select explicit controller X mode and axial mapping before confirming.")
            except ValueError as error:
                QMessageBox.warning(self, "Mach3 Turn Settings", str(error))
                return
            self.change_project(replace(self.project, machine=machine,
                                        machining=replace(self.project.machining, setup=result)))

    def about(self):
        QMessageBox.about(self, "About CNC Lathe CAD/CAM", f"CNC Lathe CAD/CAM {__version__}\nDevelopment release")

    def closeEvent(self, event):
        if self.confirm_close():
            self.clear_autosave()
            self.settings.setValue("geometry", self.saveGeometry())
            if self.active and self.setup_page is None:
                self.settings.setValue("docks", self.drawing_dock_state or self.saveState())
                if self.path:
                    center = self.canvas.mapToScene(self.canvas.viewport().rect().center())
                    self.settings.setValue("viewport/" + self.viewport_key(),
                                           [self.canvas.transform().m11(), center.x(), center.y()])
            event.accept()
        else:
            event.ignore()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true", help="exercise drawing, project persistence, DXF and offline machining, then exit")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    window = MainWindow()
    if args.smoke_test:
        from cnc_lathe.dxf import read_lines, write_lines
        from cnc_lathe.machining import Operation, generate, profile_stamp
        from cnc_lathe.lettering import installed_font_families

        window.show()
        window.actions["show_machine"].trigger()
        if window.stack.currentWidget() is not window.machining or not window.machining.tree.isVisible():
            return 1
        window.actions["show_simulation"].trigger()
        if window.stack.currentWidget() is not window.simulation or not window.simulation.slider.isVisible():
            return 1
        if not installed_font_families():
            return 1

        line = Line(-1, 0.25, 1, 0.5)
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            exchange_path = folder / "smoke.dxf"
            write_lines(exchange_path, [line])
            lines = read_lines(exchange_path, assume_inches=False, flip_y=False)
            if lines != [line]:
                return 1
            project_path = folder / "smoke.lathe.json"
            project = Project(lines, Machine("radius", "x"))
            operation = Operation("Smoke test", "External finishing", profile=(0,),
                                  profile_stamp=profile_stamp(lines, (0,)))
            project.machining = replace(project.machining, operations=(operation,))
            project.save(project_path)
            window.project = Project.load(project_path)
            if window.project.lines != lines:
                return 1
        window.activate()
        window.show()
        app.processEvents()
        if window.canvas.grab().isNull() or len(window.canvas.scene().items()) != 1:
            return 1
        if not generate(window.project, operation).motions:
            return 1
        window.tabs.setCurrentIndex(1)
        window.machining.calculate()
        app.processEvents()
        window.tabs.setCurrentIndex(2)
        window.simulation.slider.setValue(len(window.simulation.frames))
        app.processEvents()
        return int(window.machining.view.grab().isNull() or not window.machining.paths
                   or window.simulation.view.grab().isNull()
                   or window.simulation.state.remaining.area >= window.simulation.state.original.area)
    window.show()
    if not window.offer_recovery(startup=True) and window.settings.value("reopen", False, type=bool) and window.recents:
        recent = Path(window.recents[0])
        if recent.is_file():
            window.load_path(recent)
        else:
            window.statusBar().showMessage("The last project has moved or is unavailable.")
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
