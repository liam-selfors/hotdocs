# hotdocs-criterion: sha256:0f30dc989a8e577bdd1cd448160783e63d8c1dfa996a188be2106a08842e63e3
import re
import time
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
    return ENV_ROOT


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html>\n"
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
    "</script>\n"
    "<script>\n"
    "throw new Error('boom');\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_003_reads_screenshot_and_open_refusal(provisioned, tmp_path):
    page_path = tmp_path / "page.html"
    page_path.write_text(PAGE_HTML, encoding="utf-8")

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Warn").click()
        page.find(role="button", name="Export").click()

        # A download is saved by the browser process; allow it to land.
        deadline = time.monotonic() + 10
        downloads = page.downloads()
        while not downloads and time.monotonic() < deadline:
            time.sleep(0.1)
            downloads = page.downloads()

        assert page.console_errors() == ["Error: boom"]
        assert page.dialogs() == ["hi"]

        assert isinstance(downloads, list)
        assert len(downloads) == 1
        download = Path(downloads[0])
        assert download.name == "out.svg"
        assert download.parent.resolve() == (tmp_path / "downloads").resolve()

        shot = page.screenshot("home")
        expected_shot = tmp_path / "screenshots" / "home.png"
        assert Path(shot).resolve() == expected_shot.resolve()
        assert Path(shot).is_file()
        signature = b"\x89PNG\r\n\x1a\n"
        assert Path(shot).read_bytes()[: len(signature)] == signature

        message = (
            "only file paths and loopback URLs can be opened: "
            + "https://example.com/"
        )
        with pytest.raises(Exception, match=re.escape(message)) as excinfo:
            session.open("https://example.com/")
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == message
    finally:
        session.close()