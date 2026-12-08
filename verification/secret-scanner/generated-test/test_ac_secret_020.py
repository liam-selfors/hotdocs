# hotdocs-criterion: sha256:7206430142254eaaff86735511e95e478e65856da092e4aef27362c494e84095
import copy

import pytest

import secret_scanner  # noqa: F401


H = "sha1:" + "0" * 40
E = {
    "file": "verification/foo/t.py",
    "type": "AWS Access Key",
    "hashed_secret": H,
    "reason": "public-constant",
}
L = {"version": 1, "entries": [E]}
F = "^(?!/)(?!(.*/)?\\.\\.(/|$))[A-Za-z0-9_./-]+$"
HASH_PATTERN = "^sha1:[0-9a-f]{40}$"


def with_(obj, **changes):
    out = copy.deepcopy(obj)
    for k, v in changes.items():
        out[k] = v
    return out


def plus(obj, key, value):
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
        "top-values-none",
        {"version": None, "entries": None},
        ["/version: expected integer", "/entries: expected array"],
    ),
    ("version-2", with_(L, version=2), ["/version: not allowed: 2"]),
    ("version-true", with_(L, version=True), ["/version: expected integer"]),
    ("root-extra", plus(L, "extra", 1), ["/: unexpected extra"]),
    ("entry-none", with_(L, entries=[None]), ["/entries/0: expected object"]),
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
        "entry-values-none",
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
        "file-dotdot-middle",
        with_(L, entries=[with_(E, file="a/../b.py")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "file-glob",
        with_(L, entries=[with_(E, file="v/*.py")]),
        ["/entries/0/file: does not match " + F],
    ),
    (
        "hash-no-prefix",
        with_(L, entries=[with_(E, hashed_secret="0" * 40)]),
        ["/entries/0/hashed_secret: does not match " + HASH_PATTERN],
    ),
    (
        "reason-other",
        with_(L, entries=[with_(E, reason="other")]),
        ['/entries/0/reason: not allowed: "other"'],
    ),
]


@pytest.mark.parametrize(
    "instance,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_secret_020_allowlist_schema_validate(asset_runner, instance, expected):
    run = asset_runner("schemas/allowlist.schema.json")
    result = run("validate", [copy.deepcopy(instance)])
    assert list(result) == expected