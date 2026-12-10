# hotdocs-criterion: sha256:d9a9a0237e6d09a66f29e7ae0d4b21a9cd4559b88a80dfacfa5ccff62f1abc77
"""AC-ENDPOINT-015: hotdocs.toml's auth entry, unset entries, empty values,
invalid TOML, and save_config round trip (R-ENDPOINT-007)."""

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_claude_cli_auth_login_loads_and_resolves(tmp_path):
    path = _write(
        tmp_path / "a" / "hotdocs.toml",
        "[llm]\n"
        + "provider = " + '"claude-cli"' + "\n"
        + "model = " + '"m"' + "\n"
        + "auth = " + '"login"' + "\n",
    )
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "auth") == "login"

    resolved = llm_endpoint.resolve_provider("m", config)
    assert field(resolved, "auth") == "login"


def test_invalid_auth_value_raises(tmp_path):
    path = _write(
        tmp_path / "b" / "hotdocs.toml",
        "[llm]\n"
        + "provider = " + '"claude-cli"' + "\n"
        + "model = " + '"m"' + "\n"
        + "auth = " + '"token"' + "\n",
    )
    with pytest.raises(ValueError):
        llm_endpoint.load_config(path)


def test_auth_on_non_claude_cli_provider_raises(tmp_path):
    path = _write(
        tmp_path / "c" / "hotdocs.toml",
        "[llm]\n"
        + "provider = " + '"openai"' + "\n"
        + "model = " + '"m"' + "\n"
        + "auth = " + '"login"' + "\n",
    )
    with pytest.raises(ValueError):
        llm_endpoint.load_config(path)


def test_resolve_provider_config_without_auth_entry():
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


def test_invalid_toml_message(tmp_path):
    path = _write(tmp_path / "d" / "hotdocs.toml", "[llm\n")
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    assert "not valid TOML" in str(excinfo.value)


def test_empty_base_url_and_api_key_env_read_as_unset(tmp_path):
    path = _write(
        tmp_path / "e" / "hotdocs.toml",
        "[llm]\n"
        + "provider = " + '"openai"' + "\n"
        + "model = " + '"m"' + "\n"
        + "base_url = " + '""' + "\n"
        + "api_key_env = " + '""' + "\n",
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