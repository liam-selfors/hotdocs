# hotdocs-criterion: sha256:b2f93a139d175e8937762ba66a1082bd1127312a17d1abd575326631ee0bf48f
"""AC-DRV-012 (R-DRV-002): style() reads computed values, color_scheme
selects prefers-color-scheme, and an unknown color_scheme is refused."""

from pathlib import Path

import pytest

import driver_browser


REPO_ROOT = Path.home() / ".cache" / "hotdocs-test"

PAGE = (
    "<!doctype html><html><head><style>\n"
    ":root { --c: #ff0000; }\n"
    "p { color: var(--c); margin-top: 1.5em; font-size: 10px; }\n"
    "@media (prefers-color-scheme: dark) { p { color: #00ff00; } }\n"
    "</style></head><body><p>x</p></body></html>\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(scope="session")
def provisioned():
    result = driver_browser.provision(REPO_ROOT)
    if not field(result, "ok"):
        pytest.fail("browser provisioning failed: " + str(field(result, "reason")))
    return result


def write_page(tmp_path):
    path = tmp_path / "s.html"
    path.write_text(PAGE, encoding="utf-8")
    return path


def test_ac_drv_012_light_styles(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(path)
        p = page.find(css="p")
        assert p.style("color") == "rgb(255, 0, 0)"
        assert p.style("margin-top") == "15px"
        assert page.find(css="html").style("--c") == "#ff0000"
    finally:
        session.close()


def test_ac_drv_012_dark_scheme(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(path, color_scheme="dark")
        assert page.find(css="p").style("color") == "rgb(0, 255, 0)"
    finally:
        session.close()


def test_ac_drv_012_both_in_one_session(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        light = session.open(path)
        dark = session.open(path, color_scheme="dark")
        assert light.find(css="p").style("color") == "rgb(255, 0, 0)"
        assert dark.find(css="p").style("color") == "rgb(0, 255, 0)"
    finally:
        session.close()


def test_ac_drv_012_unknown_color_scheme(provisioned, tmp_path):
    path = write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        with pytest.raises(driver_browser.BrowserError) as excinfo:
            session.open(path, color_scheme="blue")
        assert str(excinfo.value) == "color_scheme is light or dark: blue"
    finally:
        session.close()