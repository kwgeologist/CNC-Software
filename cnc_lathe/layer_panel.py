"""Compact layer controls connected to the active project."""
from dataclasses import replace

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QColorDialog, QInputDialog, QMenu, QMessageBox, QTreeWidget, QTreeWidgetItem

from cnc_lathe.appearance import WEIGHTS
from cnc_lathe.icons import tool_icon
from cnc_lathe.project import Layer


class LayerPanel(QTreeWidget):
    def __init__(self, window):
        super().__init__()
        self.editor = window
        self.setHeaderLabels(["Layer", "Show", "Lock", "Color", "Qty"])
        self.setRootIsDecorated(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context_menu)
        self.itemChanged.connect(self.change_flags)
        self.itemDoubleClicked.connect(self.activate_layer)
        for column, width in enumerate((91, 35, 35, 36, 31)):
            self.setColumnWidth(column, width)

    def refresh(self):
        project = self.editor.project
        self.blockSignals(True)
        self.clear()
        for layer in project.layers:
            tile = QPixmap(14, 14)
            tile.fill(QColor(layer.color or project.job.vector))
            count = sum(entity.layer == layer.name for entity in project.lines)
            item = QTreeWidgetItem(self, [layer.name, "", "", "", str(count)])
            item.setIcon(0, tool_icon("rectangle"))
            item.setIcon(3, QIcon(tile))
            item.setCheckState(1, Qt.CheckState.Checked if layer.visible else Qt.CheckState.Unchecked)
            item.setCheckState(2, Qt.CheckState.Checked if layer.locked else Qt.CheckState.Unchecked)
            item.setToolTip(1, "Visible")
            item.setToolTip(2, "Locked")
            item.setToolTip(3, layer.style)
            if layer.name == project.active_layer:
                self.setCurrentItem(item)
        self.blockSignals(False)

    def change_flags(self, item, column):
        if column not in (1, 2):
            return
        name = item.text(0)
        checked = item.checkState(column) == Qt.CheckState.Checked
        attribute = "visible" if column == 1 else "locked"

        def apply():
            for index, layer in enumerate(self.editor.project.layers):
                if layer.name == name:
                    self.editor.change_layer(index, replace(layer, **{attribute: checked}))
                    break

        # Rebuilding the tree from inside itemChanged destroys the emitting item.
        QTimer.singleShot(0, self, apply)

    def activate_layer(self, item, column):
        if column == 0:
            self.editor.activate_layer(item.text(0))

    def context_menu(self, point):
        item = self.itemAt(point)
        menu = QMenu(self)
        menu.addAction("Add Layer…", self.add_layer)
        if item:
            index = self.indexOfTopLevelItem(item)
            layer = self.editor.project.layers[index]
            menu.addAction("Set Active", lambda: self.editor.activate_layer(layer.name))
            menu.addAction("Rename…", lambda: self.rename(index, layer))
            menu.addAction("Color…", lambda: self.color(index, layer))
            style = menu.addMenu("Line Style")
            for label in ("Solid", "Dash", "Dot"):
                style.addAction(label, lambda value=label: self.editor.change_layer(index, replace(layer, style=value)))
            weight = menu.addMenu("Lineweight")
            for value in WEIGHTS:
                action = weight.addAction("Hairline" if value == 0 else f"{value/100:.2f} mm",
                                          lambda checked=False, mm=value: self.editor.change_layer(index, replace(layer, weight=mm)))
                action.setCheckable(True)
                action.setChecked(layer.weight == value)
            for label, step in (("Move Up", -1), ("Move Down", 1)):
                action = menu.addAction(label, lambda n=step: self.reorder(index, n))
                action.setEnabled(0 <= index + step < self.topLevelItemCount())
            menu.addAction("Move Selected Entities Here",
                           lambda: self.editor.move_to_layer(layer.name)).setEnabled(bool(self.editor.selection) and not layer.locked)
            menu.addAction("Delete Empty Layer", lambda: self.delete(index)).setEnabled(
                len(self.editor.project.layers) > 1 and not layer.locked and not any(
                    entity.layer == layer.name for entity in self.editor.project.lines))
        menu.exec(self.viewport().mapToGlobal(point))

    def layer_name(self, title, current=""):
        name, accepted = QInputDialog.getText(self, title, "Name", text=current)
        name = name.strip()
        if not accepted or name == current:
            return None
        try:
            layer = Layer(name=name)
            if any(existing.name.casefold() == name.casefold() and existing.name != current
                   for existing in self.editor.project.layers):
                raise ValueError("A layer with that name already exists.")
        except ValueError as error:
            QMessageBox.warning(self, "Invalid Layer", str(error))
            return None
        return layer.name

    def add_layer(self):
        name = self.layer_name("Add Layer")
        if name:
            self.editor.change_project(replace(self.editor.project, layers=[*self.editor.project.layers, Layer(name)],
                                               active_layer=name))

    def rename(self, index, layer):
        name = self.layer_name("Rename Layer", layer.name)
        if name:
            self.editor.change_layer(index, replace(layer, name=name))

    def color(self, index, layer):
        color = QColorDialog.getColor(QColor(layer.color or self.editor.project.job.vector), self)
        if color.isValid():
            self.editor.change_layer(index, replace(layer, color=color.name()))

    def reorder(self, index, step):
        layers = self.editor.project.layers[:]
        layers[index], layers[index + step] = layers[index + step], layers[index]
        self.editor.change_project(replace(self.editor.project, layers=layers))

    def delete(self, index):
        layers = self.editor.project.layers[:]
        removed = layers.pop(index)
        project = self.editor.project
        active = layers[0].name if project.active_layer == removed.name else project.active_layer
        self.editor.change_project(replace(project, layers=layers, active_layer=active))
