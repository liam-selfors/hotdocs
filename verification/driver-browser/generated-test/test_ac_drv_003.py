# hotdocs-criterion: sha256:c0a1787c64c978835cd3fb9da8f5580624fbf5a0c1dfce761912700a5187fdbb
import re
import time
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


PAGE = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head><meta charset=\"utf-8\"><title>AC-DRV-003</title></head>\n"
    "<body>\n"
    "<button type=\"button\" id=\"warn\">Warn</button>\n"
    "<button type=\"button\" id=\"export\">Export</button>\n"
    "<script>\n"
    "document.getElementById('warn').addEventListener('click', function () {\n"
    "  alert('hi');\n"
    "});\n"
    "document.getElementById('export').addEventListener('click', function () {\n"
    "  var svg = '<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1\" height=\"1\"></svg>';\n"
    "  var blob = new Blob([svg], {type: 'image/svg+xml'});\n"
    "  var a = document.createElement('a');\n"
    "  a.href = URL.createObjectURL(blob);\n"
    "  a.download = 'out.svg';\n"
    "  document.body.appendChild(a);\n"
    "  a.click();\n"
    "  a.remove();\n"
    "});\n"
    "window.addEventListener('load', function () {\n"
    "  throw new Error('boom');\n"
    "});\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail(str(field(result, "reason")))
    return result


def _wait_for(read, predicate, timeout=10.0):
    deadline = time.monotonic() + timeout
    value = read()
    while not predicate(value) and time.monotonic() < deadline:
        time.sleep(0.1)
        value = read()
    return value


def test_ac_drv_003(provisioned, tmp_path):
    page_path = tmp_path / "index.html"
    page_path.write_text(PAGE, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Warn").click()
        page.find(role="button", name="Export").click()

        errors = _wait_for(page.console_errors, lambda v: len(v) >= 1)
        assert errors == ["Error: boom"]

        dialogs = _wait_for(page.dialogs, lambda v: len(v) >= 1)
        assert dialogs == ["hi"]

        downloads = _wait_for(page.downloads, lambda v: len(v) >= 1)
        assert len(downloads) == 1
        downloaded = Path(downloads[0])
        assert downloaded.name == "out.svg"
        assert downloaded.resolve().parent == (tmp_path / "downloads").resolve()

        shot = page.screenshot("home")
        assert Path(shot).resolve() == (tmp_path / "screenshots" / "home.png").resolve()
        assert Path(shot).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

        target = "https://example.com/"
        with pytest.raises(Exception, match=re.escape(
            "only file paths and loopback URLs can be opened: " + target
        )) as excinfo:
            session.open(target)
        assert isinstance(excinfo.value, driver_browser.BrowserError)
    finally:
        session.close()