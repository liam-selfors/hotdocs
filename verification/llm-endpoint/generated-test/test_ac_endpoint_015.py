# hotdocs-criterion: sha256:a7427ae3f1fe56f984c7acd03a4e53f839b697c229931acde3fd4e9ff9ef5b64
"""AC-ENDPOINT-015 (covers R-ENDPOINT-007): hotdocs.toml's [llm] table,
its auth entry, empty-string entries, invalid TOML, and save/load round trip."""

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "cwd"
    work.mkdir()
    monkeypatch.chdir(work)
    yield


def _write_llm_table(path, entries):
    lines = ["[llm]"]
    for key, value in entries:
        lines.append(key + " = " + _toml_str(value))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _toml_str(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped + '"'


def test_claude_cli_auth_login_loads_and_resolves(tmp_path):
    path = _write_llm_table(
        tmp_path / "hotdocs.toml",
        [("provider", "claude-cli"), ("model", "m"), ("auth", "login")],
    )
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "auth") == "login"

    resolved = llm_endpoint.resolve_provider("m", config)
    assert field(resolved, "auth") == "login"


def test_claude_cli_auth_token_is_rejected(tmp_path):
    path = _write_llm_table(
        tmp_path / "hotdocs.toml",
        [("provider", "claude-cli"), ("model", "m"), ("auth", "token")],
    )
    with pytest.raises(ValueError):
        llm_endpoint.load_config(path)


def test_auth_on_non_claude_cli_provider_is_rejected(tmp_path):
    path = _write_llm_table(
        tmp_path / "hotdocs.toml",
        [("provider", "openai"), ("model", "m"), ("auth", "login")],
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


def test_invalid_toml_raises_not_valid_toml(tmp_path):
    path = tmp_path / "hotdocs.toml"
    path.write_text("[llm\n", encoding="utf-8")
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    assert "not valid TOML" in str(excinfo.value)


def test_empty_base_url_and_api_key_env_read_as_unset(tmp_path):
    path = _write_llm_table(
        tmp_path / "hotdocs.toml",
        [
            ("provider", "openai"),
            ("model", "m"),
            ("base_url", ""),
            ("api_key_env", ""),
        ],
    )
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "base_url") is None
    assert field(config, "api_key_env") is None


def test_save_config_with_auth_round_trips(tmp_path):
    path = tmp_path / "newdir" / "hotdocs.toml"
    assert not path.exists()
    llm_endpoint.save_config(path, "claude-cli", "m", auth="login")
    config = llm_endpoint.load_config(path)
    assert config is not None
    assert field(config, "provider") == "claude-cli"
    assert field(config, "model") == "m"
    assert field(config, "auth") == "login"