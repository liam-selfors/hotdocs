# hotdocs-criterion: sha256:0366995a46cfd92a49b7b26de843dc8732182b8cf544709ec12cd8187f86b8f9
import re
import time
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AC-DRV-003</title>
</head>
<body>
<button type="button" id="warn">Warn</button>
<button type="button" id="export">Export</button>
<script>
document.getElementById("warn").addEventListener("click", function () {
  alert("hi");
});
document.getElementById("export").addEventListener("click", function () {
  var blob = new Blob(['<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>'],
                      {type: "image/svg+xml"});
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "out.svg";
  document.body.appendChild(a);
  a.click();
  a.remove();
});
</script>
<script>
throw new Error("boom");
</script>
</body>
</html>
"""


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


def _wait_for_downloads(page, timeout=10.0):
    deadline = time.monotonic() + timeout
    downloads = page.downloads()
    while not downloads and time.monotonic() < deadline:
        time.sleep(0.1)
        downloads = page.downloads()
    return downloads


def test_ac_drv_003_reads_screenshot_and_open_refusal(provisioned, tmp_path):
    page_path = tmp_path / "page.html"
    page_path.write_text(PAGE_HTML, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Warn").click()
        page.find(role="button", name="Export").click()

        downloads = _wait_for_downloads(page)

        assert page.console_errors() == ["Error: boom"]
        assert page.dialogs() == ["hi"]

        assert isinstance(downloads, list)
        assert len(downloads) == 1
        download = Path(downloads[0])
        assert download.name == "out.svg"
        assert download.resolve().parent == (tmp_path / "downloads").resolve()
        assert download.is_file()

        shot = session_page_screenshot = page.screenshot("home")
        assert Path(shot) == tmp_path / "screenshots" / "home.png"
        assert Path(session_page_screenshot).is_file()
        assert Path(shot).read_bytes()[: len(PNG_SIGNATURE)] == PNG_SIGNATURE

        expected = "only file paths and loopback URLs can be opened: https://example.com/"
        with pytest.raises(Exception, match="^" + re.escape(expected) + "$") as excinfo:
            session.open("https://example.com/")
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == expected
    finally:
        session.close()