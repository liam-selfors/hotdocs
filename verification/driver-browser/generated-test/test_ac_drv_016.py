# hotdocs-criterion: sha256:18867319500603c049cc5d83d2fd2c218a1915d1678ef0e6f8f48b8b5bdc64a6
"""AC-DRV-016: reading an unnamed member of an Element, Page or Session
raises DriverMisuse (an AttributeError) with the stated message, while
named members read without raising."""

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
    return REPO_ROOT


def _misuse(obj, member):
    with pytest.raises(Exception) as info:
        getattr(obj, member)
    return info.value


def test_ac_drv_016(provisioned, tmp_path):
    page_path = tmp_path / "d.html"
    page_path.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>d</title></head>"
        "<body><p id=\"x\">x</p></body></html>\n",
        encoding="utf-8",
    )

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        page = session.open(page_path)

        errors = [
            _misuse(page.find(css="#x"), "drag"),
            _misuse(page, "goto"),
            _misuse(session, "launch"),
        ]
        expected = [
            "browser driver: Element has no drag; see specs/architecture/test-driver-browser.md",
            "browser driver: Page has no goto; see specs/architecture/test-driver-browser.md",
            "browser driver: Session has no launch; see specs/architecture/test-driver-browser.md",
        ]

        for err in errors:
            assert isinstance(err, AttributeError), repr(err)
            assert type(err).__name__ == "DriverMisuse", repr(err)
        assert [str(err) for err in errors] == expected

        # Named members read without raising.
        drag_by = page.find(css="#x").drag_by
        url = page.url
        assert drag_by is not None
        assert url is not None
    finally:
        session.close()