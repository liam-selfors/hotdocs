# hotdocs-criterion: sha256:2700f087ce3cfbfc59160d2884730ef020c143a643fc1431e280a7ded2b5c350
from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    ENV_ROOT.mkdir(parents=True, exist_ok=True)
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return ENV_ROOT


def test_ac_drv_015_visible_text_normalisation(provisioned, tmp_path):
    body = (
        '<pre id="log">'
        + '{"id":"a"}'
        + "\n"
        + '{"id":"b"}'
        + "\n"
        + "</pre>"
        + '<table><tr id="row"><td>customers</td><td>email</td><td>string</td></tr></table>'
        + '<p class="p">  one   two  </p><p class="p">three</p>'
    )
    html = (
        "<!DOCTYPE html>\n"
        + "<html><head><meta charset=\"utf-8\"><title>t</title></head><body>"
        + body
        + "</body></html>\n"
    )
    page_path = tmp_path / "t.html"
    page_path.write_text(html, encoding="utf-8")

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(page_path)

        expected_log = '{"id":"a"}' + "\n" + '{"id":"b"}'
        assert page.find(css="#log").text() == expected_log
        assert page.find(css="#row").text() == "customers email string"
        assert page.find(css="p.p").texts() == ["one two", "three"]
    finally:
        session.close()