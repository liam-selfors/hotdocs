# hotdocs-criterion: sha256:f1dff2a8a451ae7fa4dd149be66313953503eec6539349d08798dda40e4a9894
"""AC-ENDPOINT-013 (covers R-ENDPOINT-007): load_config, save_config and
detect_providers behave as the setup helpers' interface describes."""

import os
import stat

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    return tmp_path


def test_missing_file_named_by_var_raises_value_error(isolated, monkeypatch):
    missing = isolated / "nowhere" / "hotdocs.toml"
    assert not missing.exists()
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(missing))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


def test_non_toml_file_named_by_var_raises_value_error(isolated, monkeypatch):
    bad = isolated / "bad.toml"
    bad.write_text("this is not toml at all [[[\n= = =\n")
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(bad))
    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config()
    assert "not valid TOML" in str(excinfo.value)


def test_toml_file_with_only_other_table_returns_none(isolated, monkeypatch):
    other = isolated / "other.toml"
    other.write_text('[other]\nname = "something"\ncount = 3\n')
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(other))
    assert llm_endpoint.load_config() is None


def test_save_config_creates_directory_and_round_trips(isolated):
    sub = isolated / "cfgdir" / "sub"
    assert not sub.exists()
    target = sub / "hotdocs.toml"

    llm_endpoint.save_config(target, "openai", "gpt-6-astra", timeout_seconds=900)

    assert sub.is_dir()
    assert target.is_file()

    config = llm_endpoint.load_config(target)
    assert config is not None
    assert field(config, "provider") == "openai"
    assert field(config, "model") == "gpt-6-astra"
    assert field(config, "timeout_seconds") == 900
    assert field(config, "base_url") is None
    assert field(config, "api_key_env") is None

    llm_endpoint.save_config(target, "ollama", "llama3.2")

    config = llm_endpoint.load_config(target)
    assert config is not None
    assert field(config, "provider") == "ollama"
    assert field(config, "model") == "llama3.2"
    assert field(config, "timeout_seconds") is None


def test_detect_providers_uses_only_given_env(isolated):
    bindir = isolated / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n")
    mode = os.stat(claude).st_mode
    os.chmod(claude, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH | stat.S_IRUSR)

    results = llm_endpoint.detect_providers(
        env={"PATH": str(bindir), "OPENAI_API_KEY": "k"},
        probe_ollama=False,
    )

    by_name = {}
    for entry in results:
        by_name[field(entry, "provider")] = entry

    for name in ("claude-cli", "openai", "anthropic", "gemini", "ollama"):
        assert name in by_name, name

    assert field(by_name["claude-cli"], "available") is True
    assert field(by_name["openai"], "available") is True
    assert field(by_name["anthropic"], "available") is False
    assert field(by_name["gemini"], "available") is False
    assert field(by_name["ollama"], "available") is False
    assert field(by_name["openai"], "api_key_env") == "OPENAI_API_KEY"