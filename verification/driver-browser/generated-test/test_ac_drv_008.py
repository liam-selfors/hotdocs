# hotdocs-criterion: sha256:890e8e9d71c04cc0482df47ff344908cab65446bdf8b96879ad458adacff23a7
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return REPO_ROOT


PAGE = (
    "<!DOCTYPE html>\n"
    "<html>\n"
    "<head><meta charset=\"utf-8\"><title>Page</title></head>\n"
    "<body>\n"
    "<label for=\"q\">Query</label><input id=\"q\">\n"
    "<span data-testid=\"badge\">New</span>\n"
    "<h2>Title</h2>\n"
    "</body>\n"
    "</html>\n"
)


def test_open_relative_path_and_find_selectors(provisioned, tmp_path):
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


def test_open_missing_file_raises_browser_error(provisioned, tmp_path):
    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        with pytest.raises(driver_browser.BrowserError) as excinfo:
            session.open("missing.html")
        message = str(excinfo.value)
        expected = {
            "no such file: " + str(tmp_path / "missing.html"),
            "no such file: " + str(tmp_path.resolve() / "missing.html"),
        }
        assert message in expected, message
    finally:
        session.close()