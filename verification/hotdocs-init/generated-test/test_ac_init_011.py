# hotdocs-criterion: sha256:aff11788d59859cb0fb3f2b50c6156fb36f7644a7ec0b485f05742b755b54d87
"""AC-INIT-011 (covers R-INIT-009): the declared asset
schemas/hotdocs-toml.schema.json validates the [generate] table exactly
as interface/data/HotdocsToml.md states it."""

import pytest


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
    ids=[
        "valid",
        "null-values",
        "max-attempts-below-1",
        "mode-not-allowed",
        "unexpected-key",
    ],
)
def test_ac_init_011_generate_table(asset_runner, instance, expected):
    run = asset_runner("schemas/hotdocs-toml.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected