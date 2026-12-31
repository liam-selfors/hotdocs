# hotdocs-criterion: sha256:6199c0e14f79890526638948ddf5322abdd9c8dfb06e162ff25a56e33d12a1d7
"""AC-ENDPOINT-015 (covers R-ENDPOINT-007): the [llm] table's auth entry,
resolve_provider on a config lacking auth, invalid TOML, empty strings read
as unset, and save_config round-tripping auth."""

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_claude_cli_login_auth_is_loaded_and_resolved(tmp_path):
    path = _write(
        tmp_path / "a" / "hotdocs.toml",
        '[llm]\nprovider = "claude-cli"\nmodel = "m"\nauth = "login"\n',
    )
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "auth") == "login"

    resolved = llm_endpoint.resolve_provider("m", config)
    assert field(resolved, "auth") == "login"


def test_claude_cli_token_auth_is_rejected(tmp_path):
    path = _write(
        tmp_path / "b" / "hotdocs.toml",
        '[llm]\nprovider = "claude-cli"\nmodel = "m"\nauth = "token"\n',
    )
    with pytest.raises(ValueError):
        llm_endpoint.load_config(path)


def test_auth_on_non_claude_cli_provider_is_rejected(tmp_path):
    path = _write(
        tmp_path / "c" / "hotdocs.toml",
        '[llm]\nprovider = "openai"\nmodel = "m"\nauth = "login"\n',
    )
    with pytest.raises(ValueError):
        llm_endpoint.load_config(path)


def test_resolve_provider_with_config_lacking_auth_entry():
    config = {
        "provider": "openai",
        "model": "x",
        "base_url": None,
        "api_key_env": "MY_KEY",
        "timeout_seconds": 400,
    }
    resolved = llm_endpoint.resolve_provider("gpt-6-astra", config)
    assert field(resolved, "provider") == "openai"
    assert field(resolved, "api_key_env") == "MY_KEY"
    assert field(resolved, "timeout_seconds") == 400
    assert field(resolved, "auth") is None


def test_invalid_toml_raises_not_valid_toml(tmp_path):
    path = _write(tmp_path / "d" / "hotdocs.toml", "[llm\n")
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    assert "not valid TOML" in str(excinfo.value)


def test_empty_base_url_and_api_key_env_read_as_unset(tmp_path):
    path = _write(
        tmp_path / "e" / "hotdocs.toml",
        '[llm]\nprovider = "openai"\nmodel = "m"\nbase_url = ""\napi_key_env = ""\n',
    )
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "base_url") is None
    assert field(config, "api_key_env") is None


def test_save_config_with_auth_round_trips(tmp_path):
    path = tmp_path / "f" / "hotdocs.toml"
    assert not path.exists()
    llm_endpoint.save_config(path, "claude-cli", "m", auth="login")
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "provider") == "claude-cli"
    assert field(config, "model") == "m"
    assert field(config, "auth") == "login"