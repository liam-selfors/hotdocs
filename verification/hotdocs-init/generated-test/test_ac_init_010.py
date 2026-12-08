# hotdocs-criterion: sha256:19ffa1e2f0912d88e58add4cee3e36ff40e53b131a3f7ae36cb9b53733de34c9
"""AC-INIT-010: schemas/hotdocs-toml.schema.json validates exactly the hotdocs.toml shape.

Covers: R-INIT-009
"""

import pytest

import hotdocs_init  # noqa: F401  (module under test, imported as the test spec requires)


L = {"provider": "claude-cli", "model": "m", "timeout_seconds": 300, "auth": "key"}
T = {"llm": dict(L), "generate": {"max_attempts": 1, "mode": "agentic"}}


def l_with(key, value):
    out = dict(L)
    out[key] = value
    return out


def t_with_llm(llm):
    return {"llm": llm}


def t_plus(key, value):
    out = {"llm": dict(L), "generate": dict(T["generate"])}
    out[key] = value
    return out


ALL_NONE_LLM = {}
for _key in ("provider", "model", "base_url", "api_key_env", "timeout_seconds", "auth"):
    ALL_NONE_LLM[_key] = None


CASES = [
    ("T", T, []),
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
    (
        "llm-empty",
        {"llm": {}},
        ["/llm: missing provider", "/llm: missing model"],
    ),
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
    (
        "llm-api-key",
        t_with_llm(l_with("api_key", "x")),
        ["/llm: unexpected api_key"],
    ),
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
    "instance,expected",
    [(inst, exp) for _name, inst, exp in CASES],
    ids=[name for name, _inst, _exp in CASES],
)
def test_ac_init_010_hotdocs_toml_schema(asset_runner, instance, expected):
    run = asset_runner("schemas/hotdocs-toml.schema.json")
    result = run("validate", [instance])
    assert list(result) == expected