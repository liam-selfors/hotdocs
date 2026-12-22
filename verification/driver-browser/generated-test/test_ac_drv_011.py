# hotdocs-criterion: sha256:0007d8e6615f7600358d2366efcd0252f9eda213b2661a8744e3567b14b9b2cb
import base64
import struct
import zlib
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def png_bytes(rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))


@pytest.fixture(scope="session")
def provisioned():
    REPO_ROOT.mkdir(parents=True, exist_ok=True)
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail(str(field(result, "reason")))
    return result


def build_page(tmp_path):
    data_url = "data:image/png;base64," + base64.b64encode(png_bytes()).decode("ascii")
    html = (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>Export page</title></head>\n"
        "<body>\n"
        "<img alt=\"pixel\" src=" + '"' + data_url + '"' + ">\n"
        "<button type=\"button\" id=\"export\">Export</button>\n"
        "<script>\n"
        "document.getElementById('export').addEventListener('click', function () {\n"
        "  var svg = '<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1\" height=\"1\"></svg>';\n"
        "  var blob = new Blob([svg], {type: 'image/svg+xml'});\n"
        "  var url = URL.createObjectURL(blob);\n"
        "  var a = document.createElement('a');\n"
        "  a.href = url;\n"
        "  a.download = 'out.svg';\n"
        "  document.body.appendChild(a);\n"
        "  a.click();\n"
        "  a.remove();\n"
        "});\n"
        "</script>\n"
        "</body>\n"
        "</html>\n"
    )
    page_path = tmp_path / "index.html"
    page_path.write_text(html, encoding="utf-8")
    return page_path


def test_ac_drv_011_offline_page_download_and_screenshots(provisioned, tmp_path):
    page_path = build_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)
        page.find(role="button", name="Export").click()

        first = page.downloads()
        second = page.downloads()

        page.screenshot("a")
        page.screenshot("b")

        assert page.blocked_requests() == []

        first_paths = [Path(p) for p in first]
        second_paths = [Path(p) for p in second]
        assert len(first_paths) == 1, first_paths
        assert first_paths == second_paths

        assert (tmp_path / "screenshots" / "a.png").exists()
        assert (tmp_path / "screenshots" / "b.png").exists()
    finally:
        session.close()