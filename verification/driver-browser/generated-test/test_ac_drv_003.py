# hotdocs-criterion: sha256:92b2cd27770ec705c6e351e3de75cef80b0e3e912d38368565bfb880b27926d1
import re
import time
from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    ENV_ROOT.mkdir(parents=True, exist_ok=True)
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head>\n"
    "<meta charset=\"utf-8\">\n"
    "<title>AC-DRV-003</title>\n"
    "</head>\n"
    "<body>\n"
    "<button id=\"warn\" type=\"button\">Warn</button>\n"
    "<button id=\"export\" type=\"button\">Export</button>\n"
    "<script>\n"
    "document.getElementById('warn').addEventListener('click', function () {\n"
    "  alert('hi');\n"
    "});\n"
    "document.getElementById('export').addEventListener('click', function () {\n"
    "  var svg = '<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1\" height=\"1\"></svg>';\n"
    "  var a = document.createElement('a');\n"
    "  a.href = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);\n"
    "  a.download = 'out.svg';\n"
    "  document.body.appendChild(a);\n"
    "  a.click();\n"
    "  a.remove();\n"
    "});\n"
    "</script>\n"
    "<script>\n"
    "throw new Error('boom');\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def _wait_for_downloads(page, expected, timeout=10.0):
    deadline = time.monotonic() + timeout
    downloads = list(page.downloads())
    while len(downloads) < expected and time.monotonic() < deadline:
        time.sleep(0.1)
        downloads = list(page.downloads())
    return downloads


def test_ac_drv_003(provisioned, tmp_path):
    page_path = tmp_path / "index.html"
    page_path.write_text(PAGE_HTML, encoding="utf-8")

    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Warn").click()
        page.find(role="button", name="Export").click()

        downloads = _wait_for_downloads(page, 1)

        assert page.console_errors() == ["Error: boom"]
        assert page.dialogs() == ["hi"]

        assert len(downloads) == 1
        download = Path(downloads[0])
        assert download.name == "out.svg"
        assert download.resolve().parent == (tmp_path / "downloads").resolve()
        assert download.is_file()

        shot = page.screenshot("home")
        assert Path(shot).resolve() == (tmp_path / "screenshots" / "home.png").resolve()
        assert Path(shot).is_file()
        with open(shot, "rb") as fh:
            assert fh.read(len(PNG_SIGNATURE)) == PNG_SIGNATURE

        expected = (
            "only file paths and loopback URLs can be opened: https://example.com/"
        )
        with pytest.raises(Exception, match=re.escape(expected)) as excinfo:
            session.open("https://example.com/")
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == expected
    finally:
        session.close()