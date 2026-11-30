# hotdocs-criterion: sha256:3b0cc1d5dc89b7e6e65c9b8b94acd9922adcf82eb1334fc891e3b9bc31de822c
import re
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
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return REPO_ROOT


def test_file_outside_opened_directory_is_blocked(provisioned, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (tmp_path / "outside.png").write_bytes(png_bytes())
    (site / "page.html").write_text(
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>t</title></head>"
        "<body><img src=\"../outside.png\"></body></html>\n",
        encoding="utf-8",
    )
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(site / "page.html")
        blocked = page.blocked_requests()
        candidates = [
            [(tmp_path / "outside.png").as_uri()],
            [(tmp_path.resolve() / "outside.png").as_uri()],
        ]
        assert blocked in candidates, blocked
    finally:
        session.close()


def test_console_errors_and_no_blocked_requests(provisioned, tmp_path):
    (tmp_path / "page.html").write_text(
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>t</title></head>"
        "<body><p>hello</p><script>"
        "console.log(\"info\"); console.error(\"bad\");"
        "</script></body></html>\n",
        encoding="utf-8",
    )
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(tmp_path / "page.html")
        assert page.console_errors() == ["bad"]
        assert page.blocked_requests() == []
    finally:
        session.close()


@pytest.mark.parametrize("url", ["http://example.com/", "ftp://127.0.0.1/x"])
def test_non_file_non_loopback_open_raises(provisioned, tmp_path, url):
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        expected = "only file paths and loopback URLs can be opened: " + url
        with pytest.raises(Exception, match=re.escape(expected)) as excinfo:
            session.open(url)
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == expected
    finally:
        session.close()