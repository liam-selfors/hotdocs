# hotdocs-criterion: sha256:fc4e173d9d5ba54116f2d2ac5f59814063df224e462e5dda59902d537e521efb
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    ok = result["ok"] if isinstance(result, dict) else getattr(result, "ok")
    if not ok:
        reason = result["reason"] if isinstance(result, dict) else getattr(result, "reason")
        pytest.fail("provision failed: " + str(reason))
    return result


def _page_html():
    return (
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>t</title></head>\n"
        "<body>"
        + "<pre id=\"log\">"
        + "{\"id\":\"a\"}"
        + "\n"
        + "{\"id\":\"b\"}"
        + "\n"
        + "</pre>"
        + "<table><tr id=\"row\"><td>customers</td><td>email</td><td>string</td></tr></table>"
        + "<p class=\"p\">  one   two  </p><p class=\"p\">three</p>"
        + "</body></html>\n"
    )


def test_ac_drv_015_visible_text_normalisation(provisioned, tmp_path):
    page_path = tmp_path / "t.html"
    page_path.write_text(_page_html(), encoding="utf-8")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        log_text = page.find(css="#log").text()
        assert log_text == "{\"id\":\"a\"}" + "\n" + "{\"id\":\"b\"}"

        row_text = page.find(css="#row").text()
        assert row_text == "customers email string"

        p_texts = page.find(css="p.p").texts()
        assert p_texts == ["one two", "three"]
    finally:
        session.close()