# hotdocs-criterion: sha256:7ee254d5dab25fb40fb2703b0eb693ee786198bd5f335b0bea3f93b3a773c7b6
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


@pytest.fixture
def session(provisioned, tmp_path):
    s = driver_browser.open_session(provisioned, tmp_path)
    try:
        yield s
    finally:
        s.close()


def test_request_outside_opened_directory_is_blocked(session, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (tmp_path / "outside.png").write_bytes(png_bytes())
    page_html = (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>t</title></head>\n"
        "<body><img src=\"../outside.png\"></body></html>\n"
    )
    (site / "page.html").write_text(page_html, encoding="utf-8")

    page = session.open(site / "page.html")
    blocked = page.blocked_requests()

    outside = tmp_path / "outside.png"
    candidates = {outside.as_uri(), outside.resolve().as_uri()}
    assert isinstance(blocked, list)
    assert len(blocked) == 1, blocked
    assert blocked[0] in candidates, blocked


def test_console_errors_and_no_blocked_requests(session, tmp_path):
    page_html = (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>c</title></head>\n"
        "<body><p>hello</p>\n"
        "<script>console.log(\"info\"); console.error(\"bad\");</script>\n"
        "</body></html>\n"
    )
    (tmp_path / "console.html").write_text(page_html, encoding="utf-8")

    page = session.open(tmp_path / "console.html")

    assert page.console_errors() == ["bad"]
    assert page.blocked_requests() == []


@pytest.mark.parametrize("url", ["http://example.com/", "ftp://127.0.0.1/x"])
def test_non_loopback_or_non_http_url_cannot_be_opened(session, url):
    with pytest.raises(driver_browser.BrowserError) as excinfo:
        session.open(url)
    assert str(excinfo.value) == "only file paths and loopback URLs can be opened: " + url