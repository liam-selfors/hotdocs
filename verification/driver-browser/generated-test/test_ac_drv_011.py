# hotdocs-criterion: sha256:3a0d99d9206d3dbcd7c0131d9737e84b525e8ff175f2a4bb3a58e3cec02296bb
import base64
import struct
import time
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
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


def _page_html():
    data_url = "data:image/png;base64," + base64.b64encode(png_bytes()).decode("ascii")
    script = (
        "document.getElementById('export').addEventListener('click', function () {"
        "  var blob = new Blob(['<svg xmlns=\"http://www.w3.org/2000/svg\"></svg>'], {type: 'image/svg+xml'});"
        "  var a = document.createElement('a');"
        "  a.href = URL.createObjectURL(blob);"
        "  a.download = 'out.svg';"
        "  document.body.appendChild(a);"
        "  a.click();"
        "  a.remove();"
        "});"
    )
    return (
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>Export page</title></head>\n"
        "<body>\n"
        "<img alt=\"pixel\" src=" + '"' + data_url + '"' + ">\n"
        "<button id=\"export\" type=\"button\">Export</button>\n"
        "<script>" + script + "</script>\n"
        "</body></html>\n"
    )


def test_ac_drv_011(provisioned, tmp_path):
    index = tmp_path / "index.html"
    index.write_text(_page_html(), encoding="utf-8")

    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        page = session.open(index)
        page.find(role="button", name="Export").click()

        deadline = time.monotonic() + 10
        while not page.downloads() and time.monotonic() < deadline:
            time.sleep(0.1)

        first = page.downloads()
        second = page.downloads()

        a = page.screenshot("a")
        b = page.screenshot("b")

        assert page.blocked_requests() == []

        assert len(first) == 1
        assert first == second
        assert Path(first[0]) == Path(second[0])
        assert Path(first[0]).name == "out.svg"

        assert (tmp_path / "screenshots" / "a.png").exists()
        assert (tmp_path / "screenshots" / "b.png").exists()
        assert Path(a) == tmp_path / "screenshots" / "a.png"
        assert Path(b) == tmp_path / "screenshots" / "b.png"
    finally:
        session.close()