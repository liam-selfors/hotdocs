# hotdocs-criterion: sha256:84512308919b2e1139c41ab0bb742779da7a2475d04ec114b14d6dbb9ec49556
from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail(str(field(result, "reason")))
    return result


def write_page(path, name):
    path.write_text(
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>" + name + "</title></head>\n"
        "<body><p>" + name + "</p></body>\n"
        "</html>\n",
        encoding="utf-8",
    )


def listing(directory):
    if not directory.is_dir():
        return {}
    return {
        p.name: p.read_bytes()
        for p in sorted(directory.iterdir())
    }


def test_ac_drv_013_close_saves_final_screenshots_and_second_close_is_noop(provisioned, tmp_path):
    write_page(tmp_path / "a.html", "a")
    write_page(tmp_path / "b.html", "b")

    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        session.open(tmp_path / "a.html")
        session.open(tmp_path / "b.html")
    finally:
        session.close()

    screenshots = tmp_path / "screenshots"
    first = listing(screenshots)
    assert sorted(first) == ["final-1.png", "final-2.png"]
    for name in ("final-1.png", "final-2.png"):
        assert first[name][:8] == PNG_SIGNATURE

    # The second close raises nothing and adds no file.
    session.close()

    second = listing(screenshots)
    assert sorted(second) == ["final-1.png", "final-2.png"]
    assert second == first