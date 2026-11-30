# hotdocs-criterion: sha256:44ced3e37d49025d7d29b9b9ff46bff114913d5805f84fd02af8fcbfa0790915
import os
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
    return result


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


def test_ac_drv_008(provisioned, tmp_path, tmp_path_factory, monkeypatch):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "page.html").write_text(PAGE, encoding="utf-8")

    # Make sure the relative path is resolved against tmp_path, not the cwd.
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    monkeypatch.chdir(elsewhere)

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open("sub/page.html")

        page.find(label="Query").fill("abc")
        assert page.find(css="#q").value() == "abc"
        assert page.find(test_id="badge").text() == "New"
        assert page.find(role="heading").text() == "Title"

        with pytest.raises(driver_browser.BrowserError) as info:
            session.open("missing.html")
        message = str(info.value)
        expected = {
            "no such file: " + str(tmp_path / "missing.html"),
            "no such file: " + str(tmp_path.resolve() / "missing.html"),
            "no such file: " + os.path.abspath(str(tmp_path / "missing.html")),
        }
        assert message in expected, message
    finally:
        session.close()