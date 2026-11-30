# hotdocs-criterion: sha256:fb13a5ad3aa00d722e75627cd1ce21bbdbd4dc5a1853c28c1c70d5129587d766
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
        pytest.fail("provision failed: " + str(field(result, "reason")))
    return result


def _write_page(tmp_path):
    path = tmp_path / "s.html"
    path.write_text(PAGE, encoding="utf-8")
    return path


def test_ac_drv_012_style_reads_and_color_scheme(provisioned, tmp_path):
    path = _write_page(tmp_path)
    session = driver_browser.open_session(REPO_ROOT, tmp_path)
    try:
        light = session.open(path)
        p = light.find(css="p")
        assert p.style("color") == "rgb(255, 0, 0)"
        assert p.style("margin-top") == "15px"
        assert light.find(css="html").style("--c") == "#ff0000"

        dark = session.open(path, color_scheme="dark")
        assert dark.find(css="p").style("color") == "rgb(0, 255, 0)"

        with pytest.raises(
            driver_browser.BrowserError,
            match=re.escape("color_scheme is light or dark: blue"),
        ):
            session.open(path, color_scheme="blue")
    finally:
        session.close()