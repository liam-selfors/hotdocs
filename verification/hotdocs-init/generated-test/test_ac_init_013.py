# hotdocs-criterion: sha256:73efb00126f6eae25aafee1b81e9116733ed9a4fc484b9f153f0a8c8e547a945
"""AC-INIT-013: the declared asset schemas/hotdocs-toml.schema.json validates
the [[upstream]] array of tables exactly as R-INIT-009 states."""

import pytest

import hotdocs_init  # noqa: F401  (the component under test)


SCHEMA = "schemas/hotdocs-toml.schema.json"


def _u(**changes):
    value = {"name": "dmt-2", "distribution": "biform-dmt"}
    value.update(changes)
    return value


CASES = [
    ({"upstream": [_u()]}, []),
    ({"upstream": []}, []),
    ({"upstream": _u()}, ["/upstream: expected array"]),
    ({"upstream": [None]}, ["/upstream/0: expected object"]),
    (
        {"upstream": [_u(), {}]},
        [
            "/upstream/1: missing name",
            "/upstream/1: missing distribution",
        ],
    ),
    (
        {"upstream": [{"name": None, "distribution": None}]},
        [
            "/upstream/0/name: expected string",
            "/upstream/0/distribution: expected string",
        ],
    ),
    (
        {"upstream": [_u(path="x")]},
        ["/upstream/0: unexpected path"],
    ),
    (
        {"upstream": [_u(name="a--b")]},
        [r"/upstream/0/name: does not match ^[a-z][a-z0-9]*(-[a-z0-9]+)*$"],
    ),
    (
        {"upstream": [_u(distribution=" ")]},
        [r"/upstream/0/distribution: does not match \S"],
    ),
]


@pytest.mark.parametrize(
    "instance, expected",
    CASES,
    ids=[
        "valid-one",
        "valid-empty",
        "not-array",
        "item-not-object",
        "item-missing-both",
        "item-wrong-types",
        "item-unexpected-key",
        "name-bad-pattern",
        "distribution-blank",
    ],
)
def test_ac_init_013_upstream_schema(asset_runner, instance, expected):
    run = asset_runner(SCHEMA)
    result = run("validate", [instance])
    assert list(result) == expected