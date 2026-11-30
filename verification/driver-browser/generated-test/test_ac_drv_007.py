# hotdocs-criterion: sha256:4abba30b81fdc272f5bffdd7b6b96358e324a26c7335312ec1c6d3ad42fe4dbc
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


PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Keys</title>
<style>
  body { margin: 0; padding: 10px; font-family: sans-serif; }
  .box { display: block; width: 300px; height: 40px; margin: 0 0 12px 0;
         background: #ddd; border: 1px solid #999; }
  #g { width: 300px; }
</style>
</head>
<body>
<p id="out">none</p>
<div id="d" class="box">double click me</div>
<div id="h" class="box">hover me</div>
<select id="s">
  <option value="a">a</option>
  <option value="b">b</option>
</select>
<div id="w" class="box">wheel over me</div>
<div id="g" class="box">drag me</div>
<button id="m" type="button">modifier click</button>
<input type="checkbox" id="k">
<script>
  var out = document.getElementById("out");
  function say(text) { out.textContent = text; }
  document.addEventListener("keydown", function (e) { say("key:" + e.key); });
  document.getElementById("d").addEventListener("dblclick", function () { say("dbl"); });
  document.getElementById("h").addEventListener("mouseenter", function () { say("hover"); });
  document.getElementById("s").addEventListener("change", function (e) { say("sel:" + e.target.value); });
  document.getElementById("w").addEventListener("wheel", function (e) {
    e.preventDefault();
    say("wheel");
  }, { passive: false });
  var dragging = false;
  var startX = 0;
  document.getElementById("g").addEventListener("mousedown", function (e) {
    dragging = true;
    startX = e.clientX;
  });
  document.addEventListener("mouseup", function (e) {
    if (dragging) {
      dragging = false;
      say("drag:" + Math.round(e.clientX - startX));
    }
  });
  document.getElementById("m").addEventListener("click", function (e) {
    say(e.shiftKey ? "shift" : "noshift");
  });
  document.getElementById("k").addEventListener("change", function (e) {
    say("chk:" + e.target.checked);
  });
  window.addEventListener("resize", function () { say("size:" + window.innerWidth); });
</script>
</body>
</html>
"""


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