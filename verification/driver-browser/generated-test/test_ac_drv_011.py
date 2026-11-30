# hotdocs-criterion: sha256:929a4bb2577356e602885806d95e508a1d74979a9a9d8e2b2cd7bc997e92f743
import base64
import struct
import zlib
from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def png_bytes(rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail(str(field(result, "reason")))
    return result


def build_page(tmp_path):
    data_url = "data:image/png;base64," + base64.b64encode(png_bytes()).decode("ascii")
    script = (
        "document.getElementById('export').addEventListener('click', function () {\n"
        "  var blob = new Blob(['<svg xmlns=\"http://www.w3.org/2000/svg\"></svg>'], {type: 'image/svg+xml'});\n"
        "  var a = document.createElement('a');\n"
        "  a.href = URL.createObjectURL(blob);\n"
        "  a.download = 'out.svg';\n"
        "  document.body.appendChild(a);\n"
        "  a.click();\n"
        "  a.remove();\n"
        "});\n"
    )
    html = (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>Export page</title></head>\n"
        "<body>\n"
        "<img alt=\"pixel\" src=\"" + data_url + "\">\n"
        "<button id=\"export\" type=\"button\">Export</button>\n"
        "<script>\n" + script + "</script>\n"
        "</body>\n"
        "</html>\n"
    )
    page_path = tmp_path / "page.html"
    page_path.write_text(html, encoding="utf-8")
    return page_path


def test_ac_drv_011_offline_page_download_and_screenshots(provisioned, tmp_path):
    page_path = build_page(tmp_path)
    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        page = session.open(page_path)
        page.find(role="button", name="Export").click()

        first = page.downloads()
        second = page.downloads()

        page.screenshot("a")
        page.screenshot("b")

        assert page.blocked_requests() == []

        assert len(first) == 1
        assert len(second) == 1
        assert Path(first[0]) == Path(second[0])

        assert (tmp_path / "screenshots" / "a.png").is_file()
        assert (tmp_path / "screenshots" / "b.png").is_file()
    finally:
        session.close()