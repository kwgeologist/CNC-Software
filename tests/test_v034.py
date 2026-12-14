"""Verify that supplied artwork goes through the release without redrawing it."""
from PySide6.QtGui import QImage, QColor

import cnc_lathe.machining_icons as icons
from cnc_lathe.machining_art import control_icon
from cnc_lathe.machining_panel import operation_icon
from tools.import_machining_contact_sheet import extract
from cnc_lathe.machining_icons import COLUMNS, ROWS, export_contact_sheet, install_contact_sheet
from test_v030 import desktop


def test_exact_sheet_glyphs_route_to_workspace_icons(desktop, tmp_path, monkeypatch):
    source = tmp_path/"contact-sheet.png"
    sheet = QImage(1448, 1086, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#e8f0f7"))
    for index, _ in enumerate(icons.ICON_NAMES):
        row, column = divmod(index, 5)
        x, _ = COLUMNS[column]
        y, _ = ROWS[row]
        sheet.setPixelColor(x+8, y+8, QColor(index*16, 54, 99))
    assert sheet.save(str(source))
    assets = tmp_path/"machining"
    extract(source, assets)
    local = tmp_path/"local.png"
    monkeypatch.setattr(icons, "local_sheet", lambda: local)
    monkeypatch.setattr(icons, "ICON_DIRECTORY", assets)
    assert install_contact_sheet(source, local).read_bytes() == source.read_bytes()
    for index, (label, name) in enumerate(icons.ICON_NAMES.items()):
        crop = QImage(str(assets/f"{name}.png"))
        assert crop.pixelColor(8, 8) == QColor(index*16, 54, 99)
        actual = operation_icon(label) if index < 5 else control_icon(label)
        loaded = actual.pixmap(crop.size()).toImage()
        assert loaded.pixelColor(8, 8) == crop.pixelColor(8, 8)

    preview = tmp_path/"exported.png"
    export_contact_sheet(preview)
    assert QImage(str(preview)).width() == 1440
    assert not desktop.machining.artwork_controls["Tool Library…"].icon().isNull()


def test_invalid_icon_upload_does_not_replace_existing_sheet(tmp_path):
    import pytest

    existing = tmp_path/"saved.png"
    existing.write_bytes(b"existing bytes")
    square = QImage(400, 400, QImage.Format.Format_RGB32)
    square.fill(QColor("white"))
    upload = tmp_path/"not-a-sheet.png"
    assert square.save(str(upload))
    with pytest.raises(ValueError, match="aspect ratio"):
        install_contact_sheet(upload, existing)
    assert existing.read_bytes() == b"existing bytes"


def test_bundled_sheet_matches_github_asset_digest(desktop, tmp_path, monkeypatch):
    from hashlib import sha256

    asset = icons.ICON_DIRECTORY/"contact-sheet.png"
    assert sha256(asset.read_bytes()).hexdigest() == (
        "7911fb530914f996a23a84f12e9a208bafaa6dd9a06bde520edb78af4f7d6997"
    )
    monkeypatch.setattr(icons, "local_sheet", lambda: tmp_path/"absent.png")
    for label in icons.ICON_NAMES:
        assert not icons.supplied_icon(label).isNull()
