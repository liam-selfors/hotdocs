# hotdocs-criterion: sha256:fd546ba4b73b3885e893436e67bbb61ef10530570da5db0da3790b088cbf2cc9
import copy

import pytest

import hotdocs_init  # noqa: F401  (module under test, imported as the spec requires)


L = {"provider": "claude-cli", "model": "m", "timeout_seconds": 300, "auth": "key"}
T = {"llm": L, "generate": {"max_attempts": 1, "mode": "agentic"}}


def l_with(key, value):
    out = copy.deepcopy(L)
    out[key] = value
    return out


def t_with_llm(llm):
    return {"llm": llm}


def t_plus(key, value):
    out = copy.deepcopy(T)
    out[key] = value
    return out


def all_none_llm():
    llm = {}
    for key in ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth"):
        llm[key] = None
    return llm


def l_plus(key, value):
    out = copy.deepcopy(L)
    out[key] = value
    return out


CASES = [
    ("T", copy.deepcopy(T), []),
    ("empty", {}, []),
    (
        "ollama",
        {
            "llm": {
                "provider": "ollama",
                "model": "m",
                "base_url": "http://localhost:11434",
                "api_key_env": "MY_VAR",
            }
        },
        [],
    ),
    ("none-root", None, ["/: expected object"]),
    (
        "none-tables",
        {"llm": None, "generate": None},
        ["/llm: expected object", "/generate: expected object"],
    ),
    ("verify", t_plus("verify", {}), ["/: unexpected verify"]),
    ("llm-empty", {"llm": {}}, ["/llm: missing provider", "/llm: missing model"]),
    (
        "llm-all-none",
        {"llm": all_none_llm()},
        [
            "/llm/provider: expected string",
            "/llm/model: expected string",
            "/llm/base_url: expected string",
            "/llm/api_key_env: expected string",
            "/llm/timeout_seconds: expected integer",
            "/llm/auth: expected string",
        ],
    ),
    ("api-key", t_with_llm(l_plus("api_key", "x")), ["/llm: unexpected api_key"]),
    (
        "provider-azure",
        t_with_llm(l_with("provider", "azure")),
        ['/llm/provider: not allowed: "azure"'],
    ),
    (
        "model-blank",
        t_with_llm(l_with("model", "  ")),
        [r"/llm/model: does not match \S"],
    ),
    (
        "base-url-ftp",
        t_with_llm(l_with("base_url", "ftp://x")),
        ["/llm/base_url: does not match ^($|https?://)"],
    ),
    (
        "api-key-env-digit",
        t_with_llm(l_with("api_key_env", "1X")),
        ["/llm/api_key_env: does not match ^([A-Za-z_][A-Za-z0-9_]*)?$"],
    ),
    (
        "timeout-299",
        t_with_llm(l_with("timeout_seconds", 299)),
        ["/llm/timeout_seconds: below 300"],
    ),
    (
        "auth-token",
        t_with_llm(l_with("auth", "token")),
        ['/llm/auth: not allowed: "token"'],
    ),
]


@pytest.mark.parametrize(
    "instance, expected",
    [(case[1], case[2]) for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_ac_init_010_hotdocs_toml_schema(asset_runner, instance, expected):
    run = asset_runner("schemas/hotdocs-toml.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected