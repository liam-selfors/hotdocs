# hotdocs-criterion: sha256:72d40d283c0f036cd62ccb0fbd27af1e09cb0f9517681a22510459747f120fe1
"""AC-DRV-007: keyboard, pointer, form and viewport actions reach the page's handlers."""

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
        pytest.fail("browser environment could not be provisioned: " + str(field(result, "reason")))
    return result


PAGE = (
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head>\n"
    "<meta charset=\"utf-8\">\n"
    "<title>Keys</title>\n"
    "<style>\n"
    "html, body { margin: 0; padding: 0; overflow: hidden; }\n"
    "#out { margin: 0; height: 24px; width: 300px; }\n"
    ".box { display: block; width: 200px; height: 28px; margin: 0 0 6px 0; "
    "background: #ddd; user-select: none; }\n"
    "select, label { display: block; margin: 0 0 6px 0; }\n"
    "</style>\n"
    "</head>\n"
    "<body>\n"
    "<p id=\"out\">none</p>\n"
    "<div id=\"d\" class=\"box\">Double</div>\n"
    "<div id=\"h\" class=\"box\">Hover</div>\n"
    "<select id=\"s\"><option value=\"a\">a</option><option value=\"b\">b</option></select>\n"
    "<div id=\"w\" class=\"box\">Wheel</div>\n"
    "<div id=\"g\" class=\"box\">Drag</div>\n"
    "<div id=\"m\" class=\"box\">Modifier</div>\n"
    "<label><input type=\"checkbox\" id=\"k\"> Check</label>\n"
    "<script>\n"
    "var out = document.getElementById('out');\n"
    "function write(t) { out.textContent = t; }\n"
    "document.addEventListener('keydown', function (e) { write('key:' + e.key); });\n"
    "document.getElementById('d').addEventListener('dblclick', function () { write('dbl'); });\n"
    "document.getElementById('h').addEventListener('mouseenter', function () { write('hover'); });\n"
    "document.getElementById('s').addEventListener('change', function (e) { write('sel:' + e.target.value); });\n"
    "document.getElementById('w').addEventListener('wheel', function (e) { e.preventDefault(); write('wheel'); }, { passive: false });\n"
    "var dragStart = null;\n"
    "document.getElementById('g').addEventListener('mousedown', function (e) { dragStart = e.clientX; });\n"
    "document.addEventListener('mouseup', function (e) {\n"
    "  if (dragStart !== null) { write('drag:' + Math.round(e.clientX - dragStart)); dragStart = null; }\n"
    "});\n"
    "document.getElementById('m').addEventListener('click', function (e) { if (e.shiftKey) { write('shift'); } });\n"
    "document.getElementById('k').addEventListener('change', function (e) { write('chk:' + e.target.checked); });\n"
    "window.addEventListener('resize', function () { write('size:' + window.innerWidth); });\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_007(provisioned, tmp_path):
    page_file = tmp_path / "keys.html"
    page_file.write_text(PAGE, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_file)

        def out():
            return page.find(css="#out").text()

        page.press("Escape")
        assert out() == "key:Escape"

        page.find(css="#d").dblclick()
        assert out() == "dbl"

        page.find(css="#h").hover()
        assert out() == "hover"

        page.find(css="#s").select("b")
        assert out() == "sel:b"

        page.find(css="#w").wheel(0, 50)
        assert out() == "wheel"

        page.find(css="#g").drag_by(30, 0)
        assert out() == "drag:30"

        page.find(css="#m").click(modifiers=["Shift"])
        assert out() == "shift"

        page.find(css="#k").check()
        assert out() == "chk:true"

        page.find(css="#k").uncheck()
        assert out() == "chk:false"

        page.set_size(500, 400)
        assert out() == "size:500"

        assert page.title() == "Keys"
        assert page.url().endswith("keys.html")
    finally:
        session.close()