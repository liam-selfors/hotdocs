# hotdocs-criterion: sha256:5f6761f2ce83b997a47b89c69f90466c7e043e00af259f95ebdffb0f4f9745d0
"""AC-ENDPOINT-007: hotdocs.toml discovery, validation and saving (R-ENDPOINT-007)."""

from pathlib import Path

import pytest

import llm_endpoint

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FIRST_TEXT = (
    "[llm]\n"
    'provider = "openai"\n'
    'model = "gpt-6-astra"\n'
    "timeout_seconds = 600\n"
)

SECOND_TEXT = (
    "[llm]\n"
    'provider = "ollama"\n'
    'model = "llama3.2"\n'
)


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def test_discovery_cwd_then_named_file_then_none_and_missing_named_raises(
    clean_env, monkeypatch, tmp_path
):
    work = clean_env

    # First: hotdocs.toml in the current directory.
    (work / "hotdocs.toml").write_text(FIRST_TEXT)
    first = llm_endpoint.load_config()
    assert first is not None
    assert field(first, "provider") == "openai"
    assert field(first, "model") == "gpt-6-astra"
    assert field(first, "timeout_seconds") == 600

    # Then: VAR-HOTDOCS-CONFIG names another valid file, which wins.
    other_dir = tmp_path / "elsewhere"
    other_dir.mkdir()
    named = other_dir / "named.toml"
    named.write_text(SECOND_TEXT)
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(named))
    second = llm_endpoint.load_config()
    assert second is not None
    assert field(second, "provider") == "ollama"
    assert field(second, "model") == "llama3.2"

    # Neither: no variable, no file in the current directory.
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.chdir(empty)
    assert llm_endpoint.load_config() is None

    # A named file that is missing is an error.
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(tmp_path / "does-not-exist.toml"))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


INVALID_CASES = [
    (
        "unknown_entry",
        '[llm]\nprovider = "openai"\nmodel = "gpt-6-astra"\ncolour = "blue"\n',
        "colour",
    ),
    (
        "api_key_entry",
        '[llm]\nprovider = "openai"\nmodel = "gpt-6-astra"\napi_key = "x"\n',
        "must never hold a secret",
    ),
    (
        "provider_outside_list",
        '[llm]\nprovider = "not-a-provider"\nmodel = "m"\n',
        "provider",
    ),
    (
        "no_provider",
        '[llm]\nmodel = "gpt-6-astra"\n',
        "provider",
    ),
    (
        "blank_model",
        '[llm]\nprovider = "openai"\nmodel = "  "\n',
        "model",
    ),
    (
        "timeout_too_small",
        '[llm]\nprovider = "openai"\nmodel = "gpt-6-astra"\ntimeout_seconds = 120\n',
        "timeout_seconds",
    ),
    (
        "claude_cli_base_url",
        '[llm]\nprovider = "claude-cli"\nmodel = "claude-sonnet-5"\n'
        'base_url = "https://example.invalid"\n',
        "base_url",
    ),
]


@pytest.mark.parametrize(
    "text,expected", [(c[1], c[2]) for c in INVALID_CASES], ids=[c[0] for c in INVALID_CASES]
)
def test_invalid_tables_raise_value_error_naming_the_problem(clean_env, tmp_path, text, expected):
    path = tmp_path / "bad.toml"
    path.write_text(text)
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    assert expected in str(excinfo.value)


def test_save_replaces_llm_keeps_other_and_never_writes_secret(clean_env, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "planted-value")
    path = tmp_path / "cfg" / "hotdocs.toml"
    path.parent.mkdir()
    original = (
        "[llm]\n"
        'provider = "openai"\n'
        'model = "gpt-6-astra"\n'
        'api_key_env = "OPENAI_API_KEY"\n'
        "\n"
        "[other]\n"
        'name = "keep me"\n'
        "count = 3\n"
        "flags = [1, 2, 3]\n"
    )
    path.write_text(original)

    llm_endpoint.save_config(path, "anthropic", "claude-sonnet-5")

    text = path.read_text()
    assert "planted-value" not in text

    loaded = llm_endpoint.load_config(path)
    assert loaded is not None
    assert field(loaded, "provider") == "anthropic"
    assert field(loaded, "model") == "claude-sonnet-5"

    if tomllib is not None:
        parsed = tomllib.loads(text)
        assert parsed["other"] == {"name": "keep me", "count": 3, "flags": [1, 2, 3]}
        assert parsed["llm"]["provider"] == "anthropic"
        assert parsed["llm"]["model"] == "claude-sonnet-5"
    else:
        assert "[other]" in text
        assert 'name = "keep me"' in text
        assert "count = 3" in text