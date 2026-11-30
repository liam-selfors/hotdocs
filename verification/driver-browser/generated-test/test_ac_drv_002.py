# hotdocs-criterion: sha256:f3ead13b5547739b7979656f050541cdfbbf55af18a9b7ac35937ddcaf7dd64a
import re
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
        pytest.fail(str(field(result, "reason")))
    return result


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head><meta charset=\"utf-8\"><title>AC-DRV-002</title></head>\n"
    "<body>\n"
    "<button id=\"add\" type=\"button\">Add</button>\n"
    "<label for=\"filter\">Filter</label>\n"
    "<input id=\"filter\" type=\"text\">\n"
    "<ul id=\"items\">\n"
    "<li>alpha</li>\n"
    "<li>beta</li>\n"
    "</ul>\n"
    "<script>\n"
    "document.getElementById('add').addEventListener('click', function () {\n"
    "  var li = document.createElement('li');\n"
    "  li.textContent = 'gamma';\n"
    "  document.getElementById('items').appendChild(li);\n"
    "});\n"
    "document.getElementById('filter').addEventListener('input', function (e) {\n"
    "  var q = e.target.value;\n"
    "  var items = document.querySelectorAll('#items li');\n"
    "  for (var i = 0; i < items.length; i++) {\n"
    "    items[i].style.display = items[i].textContent.indexOf(q) === -1 ? 'none' : '';\n"
    "  }\n"
    "});\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def write_page(tmp_path):
    path = tmp_path / "index.html"
    path.write_text(PAGE_HTML, encoding="utf-8")
    return path


def test_ac_drv_002_find_reads_and_actions(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(path)
        page.find(role="button", name="Add").click()
        page.find(label="Filter").fill("al")

        assert page.find(css="li").count() == 3
        assert page.find(css="li").texts() == ["alpha", "beta", "gamma"]
        assert page.find(text="alpha").visible() is True
        assert page.find(text="beta").visible() is False
        assert page.console_errors() == []
    finally:
        session.close()


def test_ac_drv_002_no_match_raises(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(path)
        with pytest.raises(
            driver_browser.BrowserError,
            match=re.escape("no element matches role=button name=\"Remove\""),
        ):
            page.find(role="button", name="Remove").click()
    finally:
        session.close()


def test_ac_drv_002_two_selectors_raises(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(path)
        with pytest.raises(
            driver_browser.BrowserError,
            match=re.escape("find takes exactly one selector"),
        ):
            page.find(css="li", role="button")
    finally:
        session.close()