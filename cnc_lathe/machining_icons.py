"""Read the user's machining contact sheet without redrawing its glyphs."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QIODevice, QRect, QSaveFile, QStandardPaths, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPixmap

from cnc_lathe import __version__

ICON_DIRECTORY = Path(__file__).parent/"art"/"machining"
ICON_NAMES = {
    "External roughing": "roughing", "External finishing": "finishing",
    "Facing": "facing", "Grooving": "grooving", "Threading": "threading",
    "Machine Setup…": "machine-setup", "Stock Setup…": "stock-setup",
    "Tool Library…": "tool-library", "Generate Toolpaths": "generate-toolpaths",
    "Fit view": "fit-view", "Play": "play", "Pause": "pause",
    "Restart": "restart", "Step": "step",
}
COLUMNS = ((39, 265), (328, 552), (629, 850), (899, 1125), (1185, 1413))
ROWS = ((157, 352), (502, 662), (796, 944))


def local_sheet():
    directory = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return Path(directory)/"CNC Lathe CAD-CAM"/"Machining Icon Sheet.png"


def sheet_tiles(image):
    if image.isNull():
        raise ValueError("Could not read the machining icon image.")
    sx, sy = image.width()/1448, image.height()/1086
    if abs(sx-sy) > .03*sy or min(sx, sy) < .24:
        raise ValueError("Select the complete machining contact sheet at its original aspect ratio.")
    tiles = {}
    for index, label in enumerate(ICON_NAMES):
        row, column = divmod(index, 5)
        x0, x1 = COLUMNS[column]
        y0, y1 = ROWS[row]
        tiles[label] = image.copy(round(x0*sx), round(y0*sy), round((x1-x0)*sx), round((y1-y0)*sy))
    return tiles


@lru_cache(maxsize=2)
def read_tiles(file, modified):
    return sheet_tiles(QImage(str(file)))


def install_contact_sheet(source, destination=None):
    """Validate the full image, then atomically save a local copy of its bytes."""
    data = Path(source).read_bytes()
    sheet_tiles(QImage.fromData(data, "PNG"))
    destination = local_sheet() if destination is None else Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    file = QSaveFile(str(destination))
    if not file.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(file.errorString())
    if file.write(data) != len(data):
        file.cancelWriting()
        raise OSError(file.errorString())
    if not file.commit():
        raise OSError(file.errorString())
    read_tiles.cache_clear()
    return destination


def supplied_image(label):
    name = ICON_NAMES.get(label)
    if not name:
        return QImage()
    for sheet in (local_sheet(), ICON_DIRECTORY/"contact-sheet.png"):
        try:
            tiles = read_tiles(sheet, sheet.stat().st_mtime_ns)
            return tiles[label]
        except (OSError, ValueError):
            continue
    return QImage(str(ICON_DIRECTORY/f"{name}.png"))


def supplied_icon(label):
    image = supplied_image(label)
    return QIcon() if image.isNull() else QIcon(QPixmap.fromImage(image))


def export_contact_sheet(destination):
    tiles = {label: supplied_image(label) for label in ICON_NAMES}
    if any(tile.isNull() for tile in tiles.values()):
        raise ValueError("Import the original machining icon sheet first.")
    output = QImage(1440, 840, QImage.Format.Format_RGB32)
    output.fill(QColor("#e5eef5"))
    with QPainter(output) as painter:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(QColor("#243e54"))
        painter.setFont(QFont("Sans Serif", 21, QFont.Weight.DemiBold))
        painter.drawText(QRect(30, 19, 1380, 54), Qt.AlignmentFlag.AlignVCenter,
                         f"CNC Lathe CAD/CAM v{__version__}  ·  Machining & Simulation")
        painter.setFont(QFont("Sans Serif", 14))
        for index, (label, tile) in enumerate(tiles.items()):
            row, col = divmod(index, 5)
            x, y = 20+col*282, 83+row*243
            painter.fillRect(QRect(x, y, 272, 231), QColor("#f2f7fa"))
            copy = tile.scaled(224, 172, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            painter.drawImage(x+(272-copy.width())//2, y+(176-copy.height())//2+8, copy)
            painter.drawText(QRect(x+2, y+184, 268, 34), Qt.AlignmentFlag.AlignCenter, label.rstrip("…"))
    if not output.save(str(destination), "PNG"):
        raise OSError("Could not write the contact sheet.")
