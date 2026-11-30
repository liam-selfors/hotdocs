# hotdocs-criterion: sha256:25bcb050015d0870e1fe6f6d83799965afc05c1ac4281885ced9d92132b1387f
from pathlib import Path

import pytest

import driver_browser


ENV_ROOT = Path.home() / ".cache" / "hotdocs-test"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(ENV_ROOT)
    if not field(result, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


def write_page(path, name):
    path.write_text(
        "<!DOCTYPE html>\n"
        + "<html lang=\"en\">\n"
        + "<head><meta charset=\"utf-8\"><title>" + name + "</title></head>\n"
        + "<body><p>" + name + "</p></body>\n"
        + "</html>\n",
        encoding="utf-8",
    )


def listing(directory):
    if not directory.is_dir():
        return []
    return sorted(p.name for p in directory.iterdir())


def test_ac_drv_013_close_saves_final_screenshots_once(provisioned, tmp_path):
    write_page(tmp_path / "a.html", "a")
    write_page(tmp_path / "b.html", "b")

    session = driver_browser.open_session(ENV_ROOT, tmp_path)
    try:
        session.open(tmp_path / "a.html")
        session.open(tmp_path / "b.html")

        session.close()

        screenshots = tmp_path / "screenshots"
        assert listing(screenshots) == ["final-1.png", "final-2.png"]
        for name in ("final-1.png", "final-2.png"):
            data = (screenshots / name).read_bytes()
            assert data[:8] == PNG_SIGNATURE

        before = {
            p.name: p.read_bytes() for p in screenshots.iterdir()
        }

        # The second close() raises nothing and adds no file.
        session.close()

        assert listing(screenshots) == ["final-1.png", "final-2.png"]
        after = {
            p.name: p.read_bytes() for p in screenshots.iterdir()
        }
        assert after == before
    finally:
        session.close()