# hotdocs-criterion: sha256:22ccde51d5374c1deba326aff17397519f5623470b050081c92cbf76d2bca078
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

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        log_text = page.find(css="#log").text()
        row_text = page.find(css="#row").text()
        p_texts = page.find(css="p.p").texts()

        assert log_text == '{"id":"a"}' + "\n" + '{"id":"b"}'
        assert row_text == "customers email string"
        assert p_texts == ["one two", "three"]
    finally:
        session.close()