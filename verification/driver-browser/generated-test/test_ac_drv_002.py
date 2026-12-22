# hotdocs-criterion: sha256:0acf18c659e731fe5e2fbb519d9bfea3ed54542cbb3d4bba4b65f7ca6bbc7132
"""AC-DRV-002: the session's find/count/texts/visible/console_errors and BrowserError messages."""

from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PAGE_HTML = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head><meta charset=\"utf-8\"><title>AC-DRV-002</title></head>\n"
    "<body>\n"
    "<button type=\"button\" id=\"add\">Add</button>\n"
    "<label for=\"filter\">Filter</label>\n"
    "<input id=\"filter\" type=\"text\">\n"
    "<ul id=\"items\">\n"
    "<li>alpha</li>\n"
    "<li>beta</li>\n"
    "</ul>\n"
    "<script>\n"
    "var list = document.getElementById('items');\n"
    "document.getElementById('add').addEventListener('click', function () {\n"
    "  var li = document.createElement('li');\n"
    "  li.textContent = 'gamma';\n"
    "  list.appendChild(li);\n"
    "});\n"
    "document.getElementById('filter').addEventListener('input', function (event) {\n"
    "  var needle = event.target.value;\n"
    "  var items = list.querySelectorAll('li');\n"
    "  for (var i = 0; i < items.length; i++) {\n"
    "    var item = items[i];\n"
    "    if (item.textContent.indexOf(needle) === -1) {\n"
    "      item.style.display = 'none';\n"
    "    } else {\n"
    "      item.style.display = '';\n"
    "    }\n"
    "  }\n"
    "});\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


def write_page(tmp_path):
    path = tmp_path / "page.html"
    path.write_text(PAGE_HTML, encoding="utf-8")
    return path


def test_find_reads_after_click_and_fill(provisioned, tmp_path):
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
    finally:
        session.close()


def test_click_on_missing_role_raises_browser_error(provisioned, tmp_path):
    page_path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)
        with pytest.raises(driver_browser.BrowserError) as excinfo:
            page.find(role="button", name="Remove").click()
        assert str(excinfo.value) == 'no element matches role=button name="Remove"'
    finally:
        session.close()


def test_find_with_two_selectors_raises_browser_error(provisioned, tmp_path):
    page_path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)
        with pytest.raises(driver_browser.BrowserError) as excinfo:
            page.find(css="li", role="button").count()
        assert str(excinfo.value) == "find takes exactly one selector"
    finally:
        session.close()