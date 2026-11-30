# hotdocs-criterion: sha256:19b764f2621cfb1335ec8c8e28edc81f5613f8e07f44c0e4f95cb7a735905e62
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


def test_ac_drv_015_visible_text_of_pre_row_and_paragraphs(provisioned, tmp_path):
    html = (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>t</title></head><body>"
        + "<pre id=\"log\">"
        + '{"id":"a"}'
        + "\n"
        + '{"id":"b"}'
        + "\n"
        + "</pre>"
        + "<table><tr id=\"row\"><td>customers</td><td>email</td><td>string</td></tr></table>"
        + "<p class=\"p\">  one   two  </p><p class=\"p\">three</p>"
        + "</body></html>\n"
    )
    page_path = tmp_path / "t.html"
    page_path.write_text(html, encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        expected_log = '{"id":"a"}' + "\n" + '{"id":"b"}'
        assert page.find(css="#log").text() == expected_log
        assert page.find(css="#row").text() == "customers email string"
        assert page.find(css="p.p").texts() == ["one two", "three"]
    finally:
        session.close()