# hotdocs-criterion: sha256:e079b9efb14bf8352da182e9f1adb8cf3ff2b12bf85cf5049a023083eaa60ca1
"""AC-DRV-013: close() saves final-<n>.png for each open page, and a second
close() raises nothing and adds no file."""

from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


def _page_html(name):
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head><meta charset=\"utf-8\"><title>" + name + "</title></head>\n"
        "<body><p>" + name + "</p></body>\n"
        "</html>\n"
    )


def _snapshot(directory):
    if not directory.is_dir():
        return {}
    return {p.name: p.read_bytes() for p in sorted(directory.iterdir())}


def test_ac_drv_013_close_saves_final_screenshots_and_second_close_is_noop(provisioned, tmp_path):
    (tmp_path / "a.html").write_text(_page_html("a"), encoding="utf-8")
    (tmp_path / "b.html").write_text(_page_html("b"), encoding="utf-8")

    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        session.open(tmp_path / "a.html")
        session.open(tmp_path / "b.html")

        session.close()

        shots = tmp_path / "screenshots"
        assert shots.is_dir()
        names = sorted(p.name for p in shots.iterdir())
        assert names == ["final-1.png", "final-2.png"]
        for name in names:
            data = (shots / name).read_bytes()
            assert data[:8] == b"\x89PNG\r\n\x1a\n"

        before = _snapshot(shots)

        # The second close() raises nothing and adds no file.
        session.close()

        after = _snapshot(shots)
        assert sorted(after) == ["final-1.png", "final-2.png"]
        assert after == before
    finally:
        session.close()