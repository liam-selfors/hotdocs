# hotdocs-criterion: sha256:d7dc5af087916abc6d87eab4d5ed6334c828a7fb1b24a6805c9282130021946a
import pytest

import ui_style


EXPECTED_RULES = [
    (
        "body",
        [
            ("margin", "0"),
            ("padding", "var(--space-5)"),
            ("background", "var(--color-bg)"),
            ("color", "var(--color-text)"),
            ("font-family", "var(--font-body)"),
            ("font-size", "var(--text-base)"),
            ("line-height", "1.5"),
        ],
    ),
    ("a", [("color", "var(--color-accent)")]),
    (
        "code, pre",
        [
            ("font-family", "var(--font-mono)"),
            ("font-size", "var(--text-sm)"),
        ],
    ),
    (
        "h1",
        [
            ("font-size", "var(--text-xl)"),
            ("margin", "0 0 var(--space-4)"),
        ],
    ),
    (
        "h2",
        [
            ("font-size", "var(--text-lg)"),
            ("margin", "var(--space-5) 0 var(--space-3)"),
        ],
    ),
    (
        ".node",
        [
            ("padding", "var(--space-2) var(--space-3)"),
            ("border", "1px solid var(--color-border)"),
            ("border-radius", "var(--radius)"),
            ("background", "var(--color-surface)"),
        ],
    ),
    (".tone-ok", [("border-left", "4px solid var(--color-ok)")]),
    (".tone-warn", [("border-left", "4px solid var(--color-warn)")]),
    (".tone-fail", [("border-left", "4px solid var(--color-fail)")]),
    (".tone-neutral", [("border-left", "4px solid var(--color-neutral)")]),
    (".edge-depends-on", [("stroke", "var(--color-edge-depends-on)")]),
    (".edge-realizes", [("stroke", "var(--color-edge-realizes)")]),
    (".edge-other", [("stroke", "var(--color-edge-other)")]),
    (".muted", [("color", "var(--color-text-muted)")]),
    (".hidden", [("display", "none")]),
    (
        ":focus-visible",
        [
            ("outline", "2px solid var(--color-focus)"),
            ("outline-offset", "2px"),
        ],
    ),
]


@pytest.mark.parametrize(
    "selector,declarations",
    EXPECTED_RULES,
    ids=[row[0] for row in EXPECTED_RULES],
)
def test_rule_declarations_match_table(asset_runner, selector, declarations):
    run = asset_runner("static/style.css")
    result = run("rule", [selector])
    expected = dict(declarations)
    assert isinstance(result, dict)
    assert result == expected
    assert list(result.keys()) == [prop for prop, _ in declarations]


def test_every_row_checked_in_one_runner(asset_runner):
    run = asset_runner("static/style.css")
    for selector, declarations in EXPECTED_RULES:
        result = run("rule", [selector])
        assert result == dict(declarations), selector
        assert list(result.keys()) == [p for p, _ in declarations], selector