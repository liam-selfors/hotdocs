# hotdocs-criterion: sha256:2f21ef1a1782715cd279d3a2a6cbc98087b0b1c5bc8594ad36d72fd964b93931
"""AC-SECRET-020: schemas/allowlist.schema.json accepts exactly the Allowlist shape.

Covers: R-SECRET-014
"""

import copy

import pytest

import secret_scanner  # noqa: F401  (module under test, per the test spec)


H = "sha1:" + "0" * 40

E = {
    "file": "verification/foo/t.py",
    "type": "AWS Access Key",
    "hashed_secret": H,
    "reason": "public-constant",
}

L = {"version": 1, "entries": [E]}

F = r"^(?!/)(?!(.*/)?\.\.(/|$))[A-Za-z0-9_./-]+$"


def with_(obj, **changes):
    """Return a deep copy of obj with each key in changes replaced."""
    out = copy.deepcopy(obj)
    for key, value in changes.items():
        out[key] = value
    return out


def plus(obj, key, value):
    """Return a deep copy of obj with one key added."""
    out = copy.deepcopy(obj)
    out[key] = value
    return out


CASES = [
    ("valid", L, []),
    (
        "valid-planted-fixture",
        with_(L, entries=[with_(E, reason="planted-fixture")]),
        [],
    ),
    ("root-none", None, ["/: expected object"]),
    ("root-empty", {}, ["/: missing version", "/: missing entries"]),
    (
        "top-level-none-values",
        {"version": None, "entries": None},
        ["/version: expected integer", "/entries: expected array"],
    ),
    ("version-2", with_(L, version=2), ["/version: not allowed: 2"]),
    ("version-true", with_(L, version=True), ["/version: expected integer"]),
    ("root-extra", plus(L, "extra", 1), ["/: unexpected extra"]),
    (
        "entry-none",
        with_(L, entries=[None]),
        ["/entries/0: expected object"],
    ),
    (
        "entry-empty",
        with_(L, entries=[{}]),
        [
            "/entries/0: missing file",
            "/entries/0: missing type",
            "/entries/0: missing hashed_secret",
            "/entries/0: missing reason",
        ],
    ),
    (
        "entry-all-none",
        with_(
            L,
            entries=[
                with_(E, file=None, type=None, hashed_secret=None, reason=None)
            ],
        ),
        [
            "/entries/0/file: expected string",
            "/entries/0/type: expected string",
            "/entries/0/hashed_secret: expected string",
            "/entries/0/reason: expected string",
        ],
    ),
    (
        "entry-extra",
        with_(L, entries=[plus(E, "x", 1)]),
        ["/entries/0: unexpected x"],
    ),
    (
        "file-dotdot-leading",
        with_(L, entries=[with_(E, file="../x.py")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "file-absolute",
        with_(L, entries=[with_(E, file="/etc/x")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "file-dotdot-inner",
        with_(L, entries=[with_(E, file="a/../b.py")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "file-glob",
        with_(L, entries=[with_(E, file="v/*.py")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "hashed-secret-no-prefix",
        with_(L, entries=[with_(E, hashed_secret="0" * 40)]),
        ["/entries/0/hashed_secret: does not match ^sha1:[0-9a-f]{40}$"],
    ),
    (
        "reason-other",
        with_(L, entries=[with_(E, reason="other")]),
        ['/entries/0/reason: not allowed: "other"'],
    ),
]


@pytest.mark.parametrize(
    "instance, expected",
    [(inst, exp) for _, inst, exp in CASES],
    ids=[name for name, _, _ in CASES],
)
def test_ac_secret_020_allowlist_schema_validation(asset_runner, instance, expected):
    run = asset_runner("schemas/allowlist.schema.json")
    result = run("validate", [copy.deepcopy(instance)])
    assert list(result) == expected