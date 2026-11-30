# hotdocs-criterion: sha256:a74d7a30ce4a4742314705b03a68408aa2ff21fcff1c6c69674ff6aa3f6ef009
import ui_style


def _write_page(tmp_path):
    html = (
        '<!doctype html><html><head>'
        + ui_style.style_element()
        + '</head><body><ul><li class="node tone-fail">x</li></ul>'
        + '<a href="#">y</a></body></html>'
    )
    path = tmp_path / "p.html"
    path.write_text(html, encoding="utf-8")
    return path


def test_ac_style_005_light_computed_styles(browser, tmp_path):
    path = _write_page(tmp_path)
    page = browser.open(path)

    li = page.find(css="li.node")
    assert li.style("border-left-color") == "rgb(209, 36, 47)"
    assert li.style("border-top-color") == "rgb(209, 217, 224)"
    assert li.style("border-left-width") == "4px"

    body = page.find(css="body")
    assert body.style("background-color") == "rgb(255, 255, 255)"

    assert page.console_errors() == []


def test_ac_style_005_dark_computed_styles(browser, tmp_path):
    path = _write_page(tmp_path)
    page = browser.open(path, color_scheme="dark")

    li = page.find(css="li.node")
    assert li.style("border-left-color") == "rgb(248, 81, 73)"

    body = page.find(css="body")
    assert body.style("background-color") == "rgb(13, 17, 23)"

    assert page.console_errors() == []