# hotdocs-criterion: sha256:d4ba8356dfc4a7d7e41ac49e4fb825e289ba6afeb049f3a463294065e05e1fb3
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
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head><meta charset=\"utf-8\"><title>List page</title></head>\n"
    "<body>\n"
    "<button type=\"button\" id=\"add\">Add</button>\n"
    "<label for=\"filter\">Filter</label>\n"
    "<input type=\"text\" id=\"filter\">\n"
    "<ul id=\"items\">\n"
    "<li>alpha</li>\n"
    "<li>beta</li>\n"
    "</ul>\n"
    "<script>\n"
    "var list = document.getElementById('items');\n"
    "var filter = document.getElementById('filter');\n"
    "function applyFilter() {\n"
    "  var q = filter.value;\n"
    "  var items = list.querySelectorAll('li');\n"
    "  for (var i = 0; i < items.length; i++) {\n"
    "    var li = items[i];\n"
    "    li.style.display = li.textContent.indexOf(q) === -1 ? 'none' : '';\n"
    "  }\n"
    "}\n"
    "document.getElementById('add').addEventListener('click', function () {\n"
    "  var li = document.createElement('li');\n"
    "  li.textContent = 'gamma';\n"
    "  list.appendChild(li);\n"
    "  applyFilter();\n"
    "});\n"
    "filter.addEventListener('input', function () { applyFilter(); });\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def write_page(tmp_path):
    path = tmp_path / "index.html"
    path.write_text(PAGE_HTML, encoding="utf-8")
    return path


def test_ac_drv_002_find_reads_and_errors(provisioned, tmp_path):
    page_path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        page.find(role="button", name="Add").click()
        page.find(label="Filter").fill("al")

        assert page.find(css="li").count() == 3
        assert page.find(css="li").texts() == ["alpha", "beta", "gamma"]
        assert page.find(text="alpha").visible() is True
        assert page.find(text="beta").visible() is False
        assert page.console_errors() == []

        with pytest.raises(driver_browser.BrowserError) as excinfo:
            page.find(role="button", name="Remove").click()
        assert str(excinfo.value) == 'no element matches role=button name="Remove"'

        with pytest.raises(
            driver_browser.BrowserError,
            match=re.escape("find takes exactly one selector"),
        ) as excinfo2:
            page.find(css="li", role="listitem").count()
        assert str(excinfo2.value) == "find takes exactly one selector"
    finally:
        session.close()