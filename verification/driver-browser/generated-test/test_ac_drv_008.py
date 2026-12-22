# hotdocs-criterion: sha256:25fdc0d70cb3e932459cf1d75fd080ba4c7c6646d2bd69ab5928fd4f94202bf7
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
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return ENV_ROOT


PAGE = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head><meta charset=\"utf-8\"><title>AC-DRV-008</title></head>\n"
    "<body>\n"
    "<label for=\"q\">Query</label><input id=\"q\">\n"
    "<span data-testid=\"badge\">New</span>\n"
    "<h2>Title</h2>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_008_relative_open_and_selectors(provisioned, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "page.html").write_text(PAGE, encoding="utf-8")

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open("sub/page.html")

        page.find(label="Query").fill("abc")
        assert page.find(css="#q").value() == "abc"
        assert page.find(test_id="badge").text() == "New"
        assert page.find(role="heading").text() == "Title"
    finally:
        session.close()


def test_ac_drv_008_missing_file(provisioned, tmp_path):
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        candidates = {
            str(tmp_path / "missing.html"),
            str(tmp_path.resolve() / "missing.html"),
        }
        pattern = (
            "^no such file: (?:"
            + "|".join(re.escape(c) for c in sorted(candidates))
            + ")$"
        )
        with pytest.raises(Exception, match=pattern) as excinfo:
            session.open("missing.html")
        assert isinstance(excinfo.value, driver_browser.BrowserError)
    finally:
        session.close()