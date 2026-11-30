# hotdocs-criterion: sha256:b4efdba65a89fe52de390974e7af89ab5bc5efad457759417f3538be7769f8a7
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"
DOC = "specs/architecture/test-driver-browser.md"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


def test_ac_drv_016_unknown_members_raise_driver_misuse(provisioned, tmp_path):
    page_path = tmp_path / "d.html"
    page_path.write_text(
        "<!DOCTYPE html>\n"
        "<html><head><meta charset=\"utf-8\"><title>d</title></head>"
        "<body><p id=\"x\">x</p></body></html>\n",
        encoding="utf-8",
    )

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)

        reads = [
            lambda: page.find(css="#x").drag,
            lambda: page.goto,
            lambda: session.launch,
        ]
        messages = []
        for read in reads:
            with pytest.raises(AttributeError) as excinfo:
                read()
            exc = excinfo.value
            assert isinstance(exc, AttributeError)
            assert type(exc).__name__ == "DriverMisuse"
            messages.append(str(exc))

        assert messages == [
            "browser driver: Element has no drag; see " + DOC,
            "browser driver: Page has no goto; see " + DOC,
            "browser driver: Session has no launch; see " + DOC,
        ]

        # Documented members are read without raising.
        drag_by = page.find(css="#x").drag_by
        assert drag_by is not None
        url = page.url
        assert url is not None
    finally:
        session.close()