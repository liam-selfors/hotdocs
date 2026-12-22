# hotdocs-criterion: sha256:8fd0106e923ffc8172f328d7d9ec5130db548258270b88f02a92a148a655fce1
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


def _page_source():
    pre_body = '{"id":"a"}' + "\n" + '{"id":"b"}' + "\n"
    return (
        "<!DOCTYPE html>\n"
        + "<html>\n"
        + "<head><meta charset=\"utf-8\"><title>t</title></head>\n"
        + "<body>"
        + "<pre id=\"log\">" + pre_body + "</pre>"
        + "<table><tr id=\"row\"><td>customers</td><td>email</td><td>string</td></tr></table>"
        + "<p class=\"p\">  one   two  </p><p class=\"p\">three</p>"
        + "</body>\n"
        + "</html>\n"
    )


def test_ac_drv_015_visible_text_normalisation(provisioned, tmp_path):
    page_path = tmp_path / "t.html"
    page_path.write_text(_page_source(), encoding="utf-8")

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