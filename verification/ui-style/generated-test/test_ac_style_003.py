# hotdocs-criterion: sha256:cf9b213268c4217da64e94b80668ce26ab9df615b339d095fabb7d8e35ed5d4a
import pytest

import ui_style


DARK_TABLE = [
    ("--color-bg", "#0d1117"),
    ("--color-surface", "#151b23"),
    ("--color-text", "#f0f6fc"),
    ("--color-text-muted", "#9198a1"),
    ("--color-border", "#3d444d"),
    ("--color-accent", "#4493f8"),
    ("--color-focus", "#4493f8"),
    ("--color-ok", "#3fb950"),
    ("--color-warn", "#d29922"),
    ("--color-fail", "#f85149"),
    ("--color-neutral", "#8b949e"),
    ("--color-edge-depends-on", "#4493f8"),
    ("--color-edge-realizes", "#3fb950"),
    ("--color-edge-other", "#db6d28"),
]

TEXT_TOKENS = ["--color-text", "--color-text-muted", "--color-accent"]
NON_TEXT_TOKENS = [
    "--color-focus",
    "--color-ok",
    "--color-warn",
    "--color-fail",
    "--color-neutral",
    "--color-edge-depends-on",
    "--color-edge-realizes",
    "--color-edge-other",
]
BACKGROUNDS = ["--color-bg", "--color-surface"]


def test_ac_style_003_dark_tokens_equal_table_in_order(asset_runner):
    assert ui_style is not None
    run = asset_runner("static/style.css")
    tokens = run("tokens", ["dark"])
    expected = dict(DARK_TABLE)
    assert dict(tokens) == expected
    assert list(tokens.keys()) == [name for name, _ in DARK_TABLE]


@pytest.mark.parametrize("background", BACKGROUNDS)
@pytest.mark.parametrize("foreground", TEXT_TOKENS)
def test_ac_style_003_text_pairs_at_least_4_5(asset_runner, foreground, background):
    run = asset_runner("static/style.css")
    light = run("contrast", [foreground, background])
    dark = run("contrast", [foreground, background, "dark"])
    assert float(light) >= 4.5, (foreground, background, "light", light)
    assert float(dark) >= 4.5, (foreground, background, "dark", dark)


@pytest.mark.parametrize("background", BACKGROUNDS)
@pytest.mark.parametrize("foreground", NON_TEXT_TOKENS)
def test_ac_style_003_non_text_pairs_at_least_3(asset_runner, foreground, background):
    run = asset_runner("static/style.css")
    light = run("contrast", [foreground, background])
    dark = run("contrast", [foreground, background, "dark"])
    assert float(light) >= 3, (foreground, background, "light", light)
    assert float(dark) >= 3, (foreground, background, "dark", dark)