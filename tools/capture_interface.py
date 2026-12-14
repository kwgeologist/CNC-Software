"""Generate visual audit evidence from the actual Qt widgets."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

from cnc_lathe.curves import Curve
from cnc_lathe.desktop import MainWindow
from cnc_lathe.dxf import read_drawing
from cnc_lathe.geometry import segments
from cnc_lathe.icons import tool_icon
from cnc_lathe.job import Job
from cnc_lathe.project import Dimension, Layer, Project
from cnc_lathe.toolbar_inventory import TOOL_GROUPS


def contact_sheet(out):
    entries = [(group, key, label) for group, tools in TOOL_GROUPS.items() for key, label in tools]
    sheet = QImage(1420, 83 * ((len(entries) + 3) // 4) + 70, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#e7edf2"))
    icons = out / "icons"
    icons.mkdir(exist_ok=True)
    with QPainter(sheet) as p:
        p.setPen(QColor("#203e55"))
        p.setFont(QFont("Sans Serif", 19, QFont.Weight.Bold))
        p.drawText(18, 33, "CNC Lathe CAD/CAM · Drawing toolbar icons")
        for index, (group, key, label) in enumerate(entries):
            x, y = (index % 4) * 355, 57 + (index // 4) * 83
            icon = tool_icon(key)
            detail = icon.pixmap(QSize(24, 24), 3.0)
            detail.setDevicePixelRatio(1)
            assert detail.width() == 72 and detail.save(str(icons / f"{key}.png"))
            p.fillRect(x + 3, y + 2, 350, 78, QColor("#f4f8fb"))
            p.drawPixmap(x + 12, y + 11, icon.pixmap(23, 23))
            p.drawPixmap(x + 39, y + 7, 64, 64, detail)
            p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
            p.drawText(x + 111, y + 22, label)
            p.setFont(QFont("Sans Serif", 8))
            p.drawText(x + 111, y + 41, group)
            p.drawText(x + 111, y + 60, f"{key}.png")
    assert sheet.save(str(out / "12-icon-contact-sheet.png"))


def capture(app, args):
    with TemporaryDirectory() as temporary:
        settings = QSettings(str(Path(temporary) / "interface.ini"), QSettings.Format.IniFormat)
        window = MainWindow(settings)
        window.resize(args.width, args.height)
        window.show()

        def shot(name):
            app.processEvents()
            if args.capture:
                assert window.grab().save(str(args.output / f"{name}.png"))

        shot("01-opening")
        assert window.stack.currentWidget() == window.opening and window.toolbar.isHidden()
        window.new_project()
        shot("02-job-setup")
        setup = window.setup_page
        assert setup.canvas.viewport().width() > 475
        setup.commit()
        app.processEvents()
        shape = [(-8, 0), (-8, 1.25), (-4.8, 1.25), (-4.8, .94), (-2.8, .75), (-1, .59), (0, .57),
                 (.84, .9), (2.8, .76), (4.4, .48), (7.75, .48), (8, .25), (8, 0)]
        lines = [geometry for sign in (1, -1) for geometry in segments((x, y * sign) for x, y in shape)]
        lines += [Dimension(-8, 1.25, 8, 1.25, layer="Dimensions", offset=2.5),
                  Dimension(-8, -1.25, -8, 1.25, layer="Dimensions", offset=.65),
                  Dimension(-8, 1.25, -4.8, 1.25, layer="Dimensions", offset=1.2)]
        window.project = Project(lines, job=Job(width=20, height=12, grid=False),
                                 layers=[Layer(), Layer("Dimensions", color="#2c669a")])
        window.path = Path("Spoke Drawing Demonstration.lathe.json")
        window.dirty = False
        window.refresh()
        window.canvas.fit_drawing()
        shot("03-drawing")
        assert window.canvas.viewport().width() > 420 and window.toolbar.isVisible()
        panel = window.docks[0]
        panel.show()
        for key, name in (("circle", "04-circle"), ("rectangle_size", "05-rectangle"), ("arc", "06-arc")):
            window.edit_vectors(key)
            app.processEvents()
            assert window.precision.isVisible() and len(window.canvas.preview) > 0
            shot(name)
        window.close_precision()
        window.canvas.items[1].setSelected(True)
        window.edit_nodes()
        shot("07-node-editing")
        menu_item = window.layers.topLevelItem(1)
        menu_item.setCheckState(2, Qt.CheckState.Checked)
        shot("08-layers")
        window.edit_vectors("dimension")
        shot("09-dimension")
        window.close_precision()
        window.change_lines(window.project.lines + [Curve(-3, -.5, .45, .45)])
        window.canvas.items[-1].setSelected(True)
        shot("10-properties")
        if args.dxf:
            entities, layers = read_drawing(args.dxf, assume_inches=True, flip_y=True)
            assert len(entities) == 25
            window.project = Project(entities, job=Job(width=24, height=6, grid=False),
                                     layers=layers, active_layer=layers[0].name)
            window.path = Path("Imported Wagon Wheel Spoke.lathe.json")
            window.refresh()
            window.canvas.fit_drawing()
            shot("11-wagon-wheel-dxf")
        window.dirty = False
        window.path = None
        window.close()
        if args.capture:
            contact_sheet(args.output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--dxf", type=Path)
    parser.add_argument("--width", type=int, default=1536)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    capture(app, args)
    print(f"Application UI verified at {args.width} × {args.height}, Qt scale {app.devicePixelRatio():g}")


if __name__ == "__main__":
    main()
