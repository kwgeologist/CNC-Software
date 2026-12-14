"""Extract and preserve the exact glyphs from the supplied contact sheet."""
import argparse
from pathlib import Path

from PySide6.QtGui import QImage

from cnc_lathe.machining_icons import ICON_DIRECTORY, ICON_NAMES, sheet_tiles


def extract(source, destination):
    tiles = sheet_tiles(QImage(str(source)))
    destination.mkdir(parents=True, exist_ok=True)
    for label, crop in tiles.items():
        if not crop.save(str(destination/f"{ICON_NAMES[label]}.png")):
            raise OSError(f"Could not save {label}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--output", type=Path, default=ICON_DIRECTORY)
    options = parser.parse_args()
    extract(options.sheet, options.output)
