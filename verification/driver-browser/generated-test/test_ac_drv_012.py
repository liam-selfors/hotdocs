# hotdocs-criterion: sha256:ccb0bc34eebc80be991b5654302e4075582b876621c1ffce2a63890140d72c57
import re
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
        pytest.fail(str(field(result, "reason")))
    return result


@pytest.fixture
def page_path(tmp_path):
    path = tmp_path / "s.html"
    path.write_text(PAGE, encoding="utf-8")
    return path


def test_ac_drv_012_open_as_is_reads_light_styles(provisioned, tmp_path, page_path):
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path)
        p = page.find(css="p")
        assert p.style("color") == "rgb(255, 0, 0)"
        assert p.style("margin-top") == "15px"
        assert page.find(css="html").style("--c") == "#ff0000"
    finally:
        session.close()


def test_ac_drv_012_open_dark_reads_dark_style(provisioned, tmp_path, page_path):
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        page = session.open(page_path, color_scheme="dark")
        assert page.find(css="p").style("color") == "rgb(0, 255, 0)"
    finally:
        session.close()


def test_ac_drv_012_open_both_in_one_session(provisioned, tmp_path, page_path):
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        light = session.open(page_path)
        dark = session.open(page_path, color_scheme="dark")
        assert light.find(css="p").style("color") == "rgb(255, 0, 0)"
        assert dark.find(css="p").style("color") == "rgb(0, 255, 0)"
    finally:
        session.close()


def test_ac_drv_012_bad_color_scheme_raises(provisioned, tmp_path, page_path):
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        with pytest.raises(
            driver_browser.BrowserError,
            match="^" + re.escape("color_scheme is light or dark: blue") + "$",
        ):
            session.open(page_path, color_scheme="blue")
    finally:
        session.close()