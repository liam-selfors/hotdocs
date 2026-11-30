# hotdocs-criterion: sha256:a005c793d0f7408a4fce3d5f7682d6e256d9d8c6d7e6c52353a81582e012b695
from pathlib import Path

import ui_style


def _asset_path():
    return Path(ui_style.__file__).parent / "static" / "style.css"


def test_ac_style_001_stylesheet_and_style_element():
    asset = _asset_path()
    assert asset.is_file(), "declared asset missing: " + str(asset)

    raw_text = asset.read_bytes().decode("utf-8")
    translated_text = asset.read_text(encoding="utf-8")
    accepted = {raw_text, translated_text}

    sheet = ui_style.stylesheet()
    assert isinstance(sheet, str)
    assert sheet in accepted

    # Read at each call: a second call returns the same text again.
    sheet_again = ui_style.stylesheet()
    assert sheet_again == sheet

    element = ui_style.style_element()
    assert isinstance(element, str)
    assert element == "<style>\n" + ui_style.stylesheet() + "</style>"

    assert "</style" not in sheet
    assert "</style" not in raw_text