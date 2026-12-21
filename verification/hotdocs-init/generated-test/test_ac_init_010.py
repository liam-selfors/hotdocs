# hotdocs-criterion: sha256:e093bc1f4a127024f01f2c19d3ad72ba1484b90a84efb35e5e2f58f8ca498f0f
"""AC-INIT-010 (covers R-INIT-009): the declared asset
schemas/hotdocs-toml.schema.json accepts exactly the hotdocs.toml shape.

The schema is exercised only through the asset_runner fixture.
"""

import copy

import pytest

import hotdocs_init  # noqa: F401  (the component under test)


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


ALL_NONE_LLM = {
    "provider": None,
    "model": None,
    "base_url": None,
    "api_key_env": None,
    "timeout_seconds": None,
    "auth": None,
}

L_PLUS_API_KEY = copy.deepcopy(L)
L_PLUS_API_KEY["api_key"] = "x"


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
    ("root-none", None, ["/: expected object"]),
    (
        "tables-none",
        {"llm": None, "generate": None},
        ["/llm: expected object", "/generate: expected object"],
    ),
    ("unexpected-verify", t_plus("verify", {}), ["/: unexpected verify"]),
    ("llm-empty", {"llm": {}}, ["/llm: missing provider"]),
    ("claude-cli-login", {"llm": {"provider": "claude-cli", "auth": "login"}}, []),
    (
        "llm-all-none",
        {"llm": ALL_NONE_LLM},
        [
            "/llm/provider: expected string",
            "/llm/model: expected string",
            "/llm/base_url: expected string",
            "/llm/api_key_env: expected string",
            "/llm/timeout_seconds: expected integer",
            "/llm/auth: expected string",
        ],
    ),
    ("llm-api-key", t_with_llm(L_PLUS_API_KEY), ["/llm: unexpected api_key"]),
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
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_init_010_schema_validates_exactly(asset_runner, instance, expected):
    run = asset_runner("schemas/hotdocs-toml.schema.json")
    result = run("validate", [copy.deepcopy(instance)])
    assert list(result) == expected


def test_ac_init_010_llm_all_none_key_order_is_as_built():
    # Guard: the all-None instance's keys are in the order the criterion gives.
    assert list(ALL_NONE_LLM) == [
        "provider",
        "model",
        "base_url",
        "api_key_env",
        "timeout_seconds",
        "auth",
    ]