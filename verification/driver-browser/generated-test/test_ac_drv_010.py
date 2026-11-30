# hotdocs-criterion: sha256:137b93cdaa937c20e63db99a1d5c31318f007379dd4688a38542fb4628a6798f
import re
from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    ENV_ROOT.mkdir(parents=True, exist_ok=True)
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


@pytest.fixture
def session(provisioned, tmp_path):
    s = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        yield s
    finally:
        s.close()


# A minimal 1x1 PNG, so the file is a real image if it were ever loaded.
PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


def test_file_outside_opened_directory_is_blocked(session, tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    outside = tmp_path / "outside.png"
    outside.write_bytes(PNG_BYTES)
    page_file = site / "page.html"
    page_file.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>t</title></head>\n"
        "<body><img src=\"../outside.png\"></body></html>\n",
        encoding="utf-8",
    )

    page = session.open(page_file)
    blocked = page.blocked_requests()

    # The page URL may be built from tmp_path as given or resolved (e.g.
    # macOS /var -> /private/var); either form names the same file.
    candidates = {outside.as_uri(), outside.resolve().as_uri()}
    assert isinstance(blocked, list)
    assert len(blocked) == 1, blocked
    assert blocked[0] in candidates, blocked


def test_console_errors_and_no_blocked_requests(session, tmp_path):
    page_file = tmp_path / "console.html"
    page_file.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>c</title></head>\n"
        "<body><p>hello</p>\n"
        "<script>\n"
        "console.log(\"info\");\n"
        "console.error(\"bad\");\n"
        "</script>\n"
        "</body></html>\n",
        encoding="utf-8",
    )

    page = session.open(page_file)

    assert page.console_errors() == ["bad"]
    assert page.blocked_requests() == []


@pytest.mark.parametrize("url", ["http://example.com/", "ftp://127.0.0.1/x"])
def test_non_file_non_loopback_targets_are_refused(session, url):
    expected = "only file paths and loopback URLs can be opened: " + url
    with pytest.raises(driver_browser.BrowserError, match=re.escape(expected)) as excinfo:
        session.open(url)
    assert str(excinfo.value) == expected