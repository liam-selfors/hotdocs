# hotdocs-criterion: sha256:1653a77488c83d37782be7705aa25feb70a15fdf411d09fc2460aa5b7d8b5eea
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
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


@pytest.fixture
def session(provisioned, tmp_path):
    s = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        yield s
    finally:
        s.close()


def test_reference_outside_opened_directory_is_blocked(session, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_bytes(png_bytes())
    page_file = site / "page.html"
    page_file.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>t</title></head>\n"
        "<body><img src=\"../outside.png\"></body></html>\n",
        encoding="utf-8",
    )

    page = session.open(page_file)
    blocked = page.blocked_requests()

    expected = {outside.as_uri(), outside.resolve().as_uri()}
    assert isinstance(blocked, list)
    assert len(blocked) == 1, blocked
    assert blocked[0] in expected, blocked


def test_console_errors_and_no_blocked_requests(session, tmp_path):
    page_file = tmp_path / "console.html"
    page_file.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>c</title></head>\n"
        "<body><p>hello</p>\n"
        "<script>console.log(\"info\"); console.error(\"bad\");</script>\n"
        "</body></html>\n",
        encoding="utf-8",
    )

    page = session.open(page_file)

    assert page.console_errors() == ["bad"]
    assert page.blocked_requests() == []


@pytest.mark.parametrize("url", ["http://example.com/", "ftp://127.0.0.1/x"])
def test_non_loopback_and_non_http_urls_are_refused(session, url):
    message = "only file paths and loopback URLs can be opened: " + url
    with pytest.raises(Exception, match="^" + re.escape(message) + "$") as excinfo:
        session.open(url)
    assert isinstance(excinfo.value, driver_browser.BrowserError)
    assert str(excinfo.value) == message