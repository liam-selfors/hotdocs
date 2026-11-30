# hotdocs-criterion: sha256:7840697b4e5266c8ee95431d3f8a4431c7911b41dd696f41a4431b0189274cb0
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


PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Keys</title>
<style>
  body { margin: 0; padding: 10px; font-family: sans-serif; }
  .box { display: block; width: 120px; height: 30px; margin: 4px;
         border: 1px solid #333; background: #eee; }
  #row { display: flex; flex-wrap: wrap; }
</style>
</head>
<body>
<p id="out">start</p>
<div id="row">
  <div id="d" class="box">dbl</div>
  <div id="h" class="box">hover</div>
  <select id="s"><option value="a">a</option><option value="b">b</option></select>
  <div id="w" class="box">wheel</div>
  <div id="g" class="box">drag</div>
  <button id="m" class="box" type="button">mod</button>
  <input id="k" type="checkbox">
</div>
<script>
  var out = document.getElementById("out");
  function say(t) { out.textContent = t; }
  document.addEventListener("keydown", function (e) { say("key:" + e.key); });
  document.getElementById("d").addEventListener("dblclick", function () { say("dbl"); });
  document.getElementById("h").addEventListener("mouseenter", function () { say("hover"); });
  document.getElementById("s").addEventListener("change", function (e) { say("sel:" + e.target.value); });
  document.getElementById("w").addEventListener("wheel", function () { say("wheel"); }, { passive: true });
  var dragStart = null;
  document.getElementById("g").addEventListener("mousedown", function (e) { dragStart = e.clientX; });
  document.addEventListener("mouseup", function (e) {
    if (dragStart !== null) {
      say("drag:" + Math.round(e.clientX - dragStart));
      dragStart = null;
    }
  });
  document.getElementById("m").addEventListener("click", function (e) {
    if (e.shiftKey) { say("shift"); }
  });
  document.getElementById("k").addEventListener("change", function (e) {
    say("chk:" + (e.target.checked ? "true" : "false"));
  });
  window.addEventListener("resize", function () { say("size:" + window.innerWidth); });
</script>
</body>
</html>
"""


def test_ac_drv_007_actions_reach_page_handlers(provisioned, tmp_path):
    page_path = tmp_path / "keys.html"
    page_path.write_text(PAGE, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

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