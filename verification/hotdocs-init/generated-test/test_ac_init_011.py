# hotdocs-criterion: sha256:671064151e7e735ed017b25439ce008d7500ddd9ef2124faba9f1afb4216a28c
"""AC-INIT-011: the hotdocs.toml schema's [generate] table, place by place (R-INIT-009)."""

import pytest

import hotdocs_init  # noqa: F401  (module under test; the schema is read via asset_runner)


CASES = [
    (
        {"generate": {"max_attempts": 1, "mode": "agentic"}},
        [],
    ),
    (
        {"generate": {"max_attempts": None, "mode": None}},
        [
            "/generate/max_attempts: expected integer",
            "/generate/mode: expected string",
        ],
    ),
    (
        {"generate": {"max_attempts": 0}},
        ["/generate/max_attempts: below 1"],
    ),
    (
        {"generate": {"mode": "fast"}},
        ['/generate/mode: not allowed: "fast"'],
    ),
    (
        {"generate": {"x": 1}},
        ["/generate: unexpected x"],
    ),
]


@pytest.mark.parametrize(
    "instance, expected",
    CASES,
    ids=["valid", "null-values", "max-attempts-below-1", "mode-not-allowed", "unexpected-key"],
)
def test_ac_init_011_generate_table_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/hotdocs-toml.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected