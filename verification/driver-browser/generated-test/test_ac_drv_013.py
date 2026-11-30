# hotdocs-criterion: sha256:cdb2f44149b99bab774ed2b01dc96a3f88b0721a2f509ea38a86927af6fb85e7
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    REPO_ROOT.mkdir(parents=True, exist_ok=True)
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return REPO_ROOT


def _write_page(path, name):
    path.write_text(
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>" + name + "</title></head>\n"
        "<body><p>" + name + "</p></body>\n"
        "</html>\n",
        encoding="utf-8",
    )


def _snapshot(directory):
    if not directory.is_dir():
        return {}
    return {
        p.name: p.read_bytes()
        for p in sorted(directory.iterdir())
    }


def test_ac_drv_013_close_saves_final_screenshots_and_second_close_is_noop(provisioned, tmp_path):
    page_a = tmp_path / "a.html"
    page_b = tmp_path / "b.html"
    _write_page(page_a, "a")
    _write_page(page_b, "b")

    screenshots = tmp_path / "screenshots"

    session = driver_browser.open_session(provisioned, tmp_path)
    try:
        session.open(page_a)
        session.open(page_b)

        session.close()

        assert screenshots.is_dir()
        names = sorted(p.name for p in screenshots.iterdir())
        assert names == ["final-1.png", "final-2.png"]
        for name in names:
            with open(screenshots / name, "rb") as handle:
                assert handle.read(8) == PNG_MAGIC

        before = _snapshot(screenshots)

        session.close()  # must raise nothing

        after = _snapshot(screenshots)
        assert sorted(after) == ["final-1.png", "final-2.png"]
        assert after == before
    finally:
        session.close()