# hotdocs-criterion: sha256:c8ef33aa486fb8c0cc60564a74344bc0c1c57ac2f685d1dfaa8be03a9c8cdb2d
import ui_style  # noqa: F401


EXPECTED_TOKENS = [
    ("--color-bg", "#ffffff"),
    ("--color-surface", "#f6f8fa"),
    ("--color-text", "#1f2328"),
    ("--color-text-muted", "#59636e"),
    ("--color-border", "#d1d9e0"),
    ("--color-accent", "#0969da"),
    ("--color-focus", "#0969da"),
    ("--color-ok", "#1a7f37"),
    ("--color-warn", "#9a6700"),
    ("--color-fail", "#d1242f"),
    ("--color-neutral", "#6e7781"),
    ("--color-edge-depends-on", "#0969da"),
    ("--color-edge-realizes", "#1a7f37"),
    ("--color-edge-other", "#bc4c00"),
    ("--font-body", 'system-ui, -apple-system, "Segoe UI", sans-serif'),
    ("--font-mono", "ui-monospace, Menlo, Consolas, monospace"),
    ("--text-sm", "0.875rem"),
    ("--text-base", "1rem"),
    ("--text-lg", "1.25rem"),
    ("--text-xl", "1.5rem"),
    ("--space-1", "4px"),
    ("--space-2", "8px"),
    ("--space-3", "12px"),
    ("--space-4", "16px"),
    ("--space-5", "24px"),
    ("--radius", "6px"),
]


def test_ac_style_002_root_tokens_and_rule(asset_runner):
    run = asset_runner("static/style.css")

    expected = dict(EXPECTED_TOKENS)
    expected_keys = [k for k, _ in EXPECTED_TOKENS]

    tokens = run("tokens", [])
    assert isinstance(tokens, dict)
    assert dict(tokens) == expected
    assert list(tokens.keys()) == expected_keys

    rule = run("rule", [":root"])
    assert isinstance(rule, dict)
    expected_rule = dict(expected)
    expected_rule["color-scheme"] = "light dark"
    assert dict(rule) == expected_rule
    assert list(rule.keys()) == expected_keys + ["color-scheme"]
    assert list(rule.keys())[-1] == "color-scheme"