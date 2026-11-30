# hotdocs-criterion: sha256:6310386e4bf449dae3bc8cf21e17f5c8690ffc5213d3a22e28e38e1072e9ecf0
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
    "<head>\n"
    "<meta charset=\"utf-8\">\n"
    "<title>Keys</title>\n"
    "<style>\n"
    "html, body { margin: 0; padding: 0; }\n"
    "body { width: 480px; height: 380px; position: relative; overflow: hidden; }\n"
    ".box { position: absolute; width: 60px; height: 40px; background: #ccc; }\n"
    "#out { position: absolute; left: 10px; top: 10px; width: 200px; height: 30px; margin: 0; }\n"
    "#d { left: 10px; top: 60px; }\n"
    "#h { left: 400px; top: 300px; }\n"
    "#s { position: absolute; left: 100px; top: 60px; width: 80px; height: 30px; }\n"
    "#w { left: 220px; top: 60px; }\n"
    "#g { left: 10px; top: 160px; width: 200px; }\n"
    "#m { left: 300px; top: 160px; }\n"
    "#k { position: absolute; left: 10px; top: 260px; width: 20px; height: 20px; margin: 0; }\n"
    "</style>\n"
    "</head>\n"
    "<body>\n"
    "<p id=\"out\">none</p>\n"
    "<div id=\"d\" class=\"box\">d</div>\n"
    "<div id=\"h\" class=\"box\">h</div>\n"
    "<select id=\"s\"><option value=\"a\">a</option><option value=\"b\">b</option></select>\n"
    "<div id=\"w\" class=\"box\">w</div>\n"
    "<div id=\"g\" class=\"box\">g</div>\n"
    "<button id=\"m\" class=\"box\">m</button>\n"
    "<input type=\"checkbox\" id=\"k\">\n"
    "<script>\n"
    "var out = document.getElementById('out');\n"
    "function show(t) { out.textContent = t; }\n"
    "document.addEventListener('keydown', function (e) { show('key:' + e.key); });\n"
    "document.getElementById('d').addEventListener('dblclick', function () { show('dbl'); });\n"
    "document.getElementById('h').addEventListener('mouseenter', function () { show('hover'); });\n"
    "document.getElementById('s').addEventListener('change', function (e) { show('sel:' + e.target.value); });\n"
    "document.getElementById('w').addEventListener('wheel', function (e) { e.preventDefault(); show('wheel'); }, { passive: false });\n"
    "var dragStart = null;\n"
    "document.getElementById('g').addEventListener('mousedown', function (e) { dragStart = e.clientX; });\n"
    "document.addEventListener('mouseup', function (e) {\n"
    "  if (dragStart !== null) { show('drag:' + Math.round(e.clientX - dragStart)); dragStart = null; }\n"
    "});\n"
    "document.getElementById('m').addEventListener('click', function (e) { if (e.shiftKey) { show('shift'); } });\n"
    "document.getElementById('k').addEventListener('change', function (e) { show('chk:' + e.target.checked); });\n"
    "window.addEventListener('resize', function () { show('size:' + window.innerWidth); });\n"
    "</script>\n"
    "</body>\n"
    "</html>\n"
)


def test_ac_drv_007_actions_and_reads(provisioned, tmp_path):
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