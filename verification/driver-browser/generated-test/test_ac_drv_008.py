# hotdocs-criterion: sha256:8d3f0f55502c7367a041cd7828e7e99a62dbfa8f455ebfdbecf75f1cae295da9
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
    return ENV_ROOT


PAGE_HTML = (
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


def test_open_relative_path_and_find_by_label_test_id_and_role(provisioned, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "page.html").write_text(PAGE_HTML, encoding="utf-8")

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open("sub/page.html")
        page.find(label="Query").fill("abc")
        assert page.find(css="#q").value() == "abc"
        assert page.find(test_id="badge").text() == "New"
        assert page.find(role="heading").text() == "Title"
    finally:
        session.close()


def test_open_missing_file_raises_no_such_file(provisioned, tmp_path):
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        expected = "no such file: " + str(tmp_path / "missing.html")
        with pytest.raises(Exception, match="^" + re.escape(expected) + "$") as excinfo:
            session.open("missing.html")
        assert isinstance(excinfo.value, driver_browser.BrowserError)
        assert str(excinfo.value) == expected
    finally:
        session.close()