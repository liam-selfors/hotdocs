# hotdocs-criterion: sha256:9dbfa1f6a3c1828dca76d39b527c35cd22c03ea857b83788308ef32dc3a7221d
import pytest

import hotdocs_init  # noqa: F401  (module under test, imported as the test spec requires)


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