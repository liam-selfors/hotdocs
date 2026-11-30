# hotdocs-criterion: sha256:dd938abf45a3711c26cc75823b30627c1f70986ab26f9020668e36273ea93dcb
import base64
import struct
import time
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
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


def build_page(tmp_path):
    data_url = "data:image/png;base64," + base64.b64encode(png_bytes()).decode("ascii")
    script = (
        "document.getElementById('export').addEventListener('click', function () {"
        " var blob = new Blob(['<svg xmlns=\"http://www.w3.org/2000/svg\"></svg>'],"
        " {type: 'image/svg+xml'});"
        " var a = document.createElement('a');"
        " a.href = URL.createObjectURL(blob);"
        " a.download = 'out.svg';"
        " document.body.appendChild(a);"
        " a.click();"
        " a.remove();"
        "});"
    )
    html = (
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>Export</title></head>"
        "<body>"
        "<img alt=\"pixel\" src=" + '"' + data_url + '"' + ">"
        "<button id=\"export\" type=\"button\">Export</button>"
        "<script>" + script + "</script>"
        "</body></html>\n"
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

        # Allow the download to finish saving before reading it.
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not page.downloads():
            time.sleep(0.1)

        first = page.downloads()
        second = page.downloads()

        page.screenshot("a")
        page.screenshot("b")

        assert page.blocked_requests() == []

        assert len(first) == 1
        assert first == second
        assert Path(first[0]) == Path(second[0])

        assert (tmp_path / "screenshots" / "a.png").is_file()
        assert (tmp_path / "screenshots" / "b.png").is_file()
    finally:
        session.close()