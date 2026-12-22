# hotdocs-criterion: sha256:3702ddbbb1011245ca107dfc75d992dd69c8c919ccf3979a6d3edebee49fe8ea
import os
from pathlib import Path

import pytest

import llm_endpoint

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def toml_table(name, entries):
    text = "[" + name + "]\n"
    for key, value in entries:
        text = text + key + " = " + repr(value) + "\n"
    return text


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return tmp_path


def test_discovery_order_and_missing_named_file(isolated, monkeypatch):
    work = Path.cwd()
    (work / "hotdocs.toml").write_text(
        toml_table("llm", [("provider", "anthropic"), ("model", "claude-sonnet-5")]),
        encoding="utf-8",
    )
    other = isolated / "elsewhere" / "named.toml"
    other.parent.mkdir()
    other.write_text(
        toml_table(
            "llm",
            [
                ("provider", "ollama"),
                ("model", "llama3.2"),
                ("base_url", "http://localhost:11434"),
            ],
        ),
        encoding="utf-8",
    )

    first = llm_endpoint.load_config()
    assert first is not None
    assert field(first, "provider") == "anthropic"
    assert field(first, "model") == "claude-sonnet-5"
    assert field(first, "base_url") is None
    assert field(first, "api_key_env") is None
    assert field(first, "timeout_seconds") is None
    assert field(first, "auth") is None

    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(other))
    second = llm_endpoint.load_config()
    assert second is not None
    assert field(second, "provider") == "ollama"
    assert field(second, "model") == "llama3.2"
    assert field(second, "base_url") == "http://localhost:11434"

    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    empty = isolated / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    assert llm_endpoint.load_config() is None

    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(isolated / "does-not-exist.toml"))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


INVALID_CASES = [
    (
        "unknown_entry",
        [("provider", "anthropic"), ("model", "claude-sonnet-5"), ("colourscheme", "x")],
        "colourscheme",
    ),
    (
        "api_key_entry",
        [("provider", "anthropic"), ("model", "claude-sonnet-5"), ("api_key", "x")],
        "must never hold a secret",
    ),
    (
        "provider_outside_list",
        [("provider", "nosuchprovider"), ("model", "m")],
        "provider",
    ),
    (
        "no_provider",
        [("model", "claude-sonnet-5")],
        "provider",
    ),
    (
        "blank_model",
        [("provider", "anthropic"), ("model", "  ")],
        "model",
    ),
    (
        "timeout_too_small",
        [("provider", "anthropic"), ("model", "claude-sonnet-5"), ("timeout_seconds", 120)],
        "timeout_seconds",
    ),
    (
        "claude_cli_base_url",
        [("provider", "claude-cli"), ("model", "claude-sonnet-5"), ("base_url", "http://localhost:9999")],
        "base_url",
    ),
]


@pytest.mark.parametrize(
    "name,entries,expected", INVALID_CASES, ids=[c[0] for c in INVALID_CASES]
)
def test_invalid_tables_raise_value_error(isolated, name, entries, expected):
    path = isolated / (name + ".toml")
    path.write_text(toml_table("llm", entries), encoding="utf-8")
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    message = str(excinfo.value)
    assert message.strip()
    assert expected in message


def test_save_config_replaces_llm_only_and_never_writes_key(isolated, monkeypatch):
    planted = "planted-value"
    monkeypatch.setenv("OPENAI_API_KEY", planted)
    path = isolated / "cfg" / "hotdocs.toml"
    path.parent.mkdir()
    path.write_text(
        toml_table("llm", [("provider", "anthropic"), ("model", "claude-sonnet-5")])
        + "\n"
        + toml_table("other", [("name", "keep-me"), ("count", 3)]),
        encoding="utf-8",
    )

    llm_endpoint.save_config(
        path, "openai", "gpt-6-astra", api_key_env="OPENAI_API_KEY"
    )

    text = path.read_text(encoding="utf-8")
    assert planted not in text

    loaded = llm_endpoint.load_config(path)
    assert loaded is not None
    assert field(loaded, "provider") == "openai"
    assert field(loaded, "model") == "gpt-6-astra"
    assert field(loaded, "api_key_env") == "OPENAI_API_KEY"

    if tomllib is not None:
        parsed = tomllib.loads(text)
        assert parsed["other"] == {"name": "keep-me", "count": 3}
        assert parsed["llm"]["provider"] == "openai"
    else:
        assert "keep-me" in text
        assert "[other]" in text