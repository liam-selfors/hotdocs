# hotdocs-criterion: sha256:4ab66bee2ff5c826a296e3e5d8d1e2d1597273a1a886fb9107479605e97129ea
import functools
import http.server
import struct
import threading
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
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return REPO_ROOT


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def test_external_image_blocked_local_image_allowed(provisioned, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "pic.png").write_bytes(png_bytes())
    html = (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>Images</title></head>\n"
        "<body>\n"
        "<img src=\"https://example.com/x.png\">\n"
        "<img src=\"pic.png\">\n"
        "</body></html>\n"
    )
    (site / "index.html").write_text(html, encoding="utf-8")

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(site / "index.html")
        assert page.blocked_requests() == ["https://example.com/x.png"]
    finally:
        session.close()


def test_loopback_page_not_blocked_and_fixed_locale_and_timezone(provisioned, tmp_path):
    site = tmp_path / "served"
    site.mkdir()
    html = (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>Env</title></head>\n"
        "<body>\n"
        "<p data-testid=\"lang\"></p>\n"
        "<p data-testid=\"tz\"></p>\n"
        "<script>\n"
        "document.querySelector('[data-testid=lang]').textContent = navigator.language;\n"
        "document.querySelector('[data-testid=tz]').textContent = "
        "Intl.DateTimeFormat().resolvedOptions().timeZone;\n"
        "</script>\n"
        "</body></html>\n"
    )
    (site / "index.html").write_text(html, encoding="utf-8")

    handler = functools.partial(_QuietHandler, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        session = driver_browser.open_session(provisioned, tmp_path)
        try:
            page = session.open("http://127.0.0.1:" + str(port) + "/")
            assert page.blocked_requests() == []
            assert page.find(test_id="lang").text() == "en-US"
            assert page.find(test_id="tz").text() == "UTC"
        finally:
            session.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)