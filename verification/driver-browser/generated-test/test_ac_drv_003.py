# hotdocs-criterion: sha256:6091238c5cd7e369fcda070d72fafb1212ba61d2f5a2de6c05591e4b142fa1c7
import re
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
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head>\n"
    "<meta charset=\"utf-8\">\n"
    "<title>AC-DRV-003</title>\n"
    "<link rel=\"icon\" href=\"data:,\">\n"
    "</head>\n"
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
    "});\n"
    "window.addEventListener('load', function () {\n"
    "  throw new Error('boom');\n"
    "});\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_003(provisioned, tmp_path):
    page_path = tmp_path / "index.html"
    page_path.write_text(PAGE_HTML, encoding="utf-8")

    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Warn").click()
        page.find(role="button", name="Export").click()

        assert page.console_errors() == ["Error: boom"]
        assert page.dialogs() == ["hi"]

        downloads = page.downloads()
        assert isinstance(downloads, list)
        assert len(downloads) == 1
        downloaded = Path(downloads[0])
        assert downloaded.name == "out.svg"
        assert downloaded.parent.resolve() == (tmp_path / "downloads").resolve()

        shot = page.screenshot("home")
        assert Path(shot).resolve() == (tmp_path / "screenshots" / "home.png").resolve()
        assert Path(shot).is_file()
        assert Path(shot).read_bytes()[: len(PNG_SIGNATURE)] == PNG_SIGNATURE

        expected = "only file paths and loopback URLs can be opened: https://example.com/"
        with pytest.raises(driver_browser.BrowserError, match=re.escape(expected)) as excinfo:
            session.open("https://example.com/")
        assert str(excinfo.value) == expected
    finally:
        session.close()