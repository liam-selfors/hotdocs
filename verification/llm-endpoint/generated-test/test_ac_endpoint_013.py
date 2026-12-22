# hotdocs-criterion: sha256:18af8a147a95b3491707ba8a2a711e1c4e9066801ddb709c84bee712992ef70a
import os
import stat

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def clean_cwd(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    return work


def test_load_config_missing_file_named_by_var_raises(tmp_path, clean_cwd, monkeypatch):
    missing = tmp_path / "nowhere" / "hotdocs.toml"
    assert not missing.exists()
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(missing))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


def test_load_config_non_toml_file_named_by_var_raises(tmp_path, clean_cwd, monkeypatch):
    bad = tmp_path / "bad.toml"
    bad.write_text("this is = = not [valid toml\n[[[\n", encoding="utf-8")
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(bad))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


def test_load_config_only_other_table_returns_none(tmp_path, clean_cwd, monkeypatch):
    other = tmp_path / "other.toml"
    other.write_text('[other]\nkey = "value"\n', encoding="utf-8")
    monkeypatch.setenv("VAR_HOTDOCS_CONFIG", str(other))
    assert llm_endpoint.load_config() is None
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    assert llm_endpoint.load_config(other) is None


def test_save_config_creates_directory_and_round_trips(tmp_path, clean_cwd):
    sub = tmp_path / "cfg" / "sub"
    assert not sub.exists()
    path = sub / "hotdocs.toml"

    llm_endpoint.save_config(path, "openai", "gpt-6-astra", timeout_seconds=900)

    assert sub.is_dir()
    assert path.is_file()
    cfg = llm_endpoint.load_config(path)
    assert cfg is not None
    assert field(cfg, "provider") == "openai"
    assert field(cfg, "model") == "gpt-6-astra"
    assert field(cfg, "timeout_seconds") == 900
    assert field(cfg, "base_url") is None
    assert field(cfg, "api_key_env") is None

    llm_endpoint.save_config(path, "ollama", "llama3.2")

    cfg2 = llm_endpoint.load_config(path)
    assert cfg2 is not None
    assert field(cfg2, "provider") == "ollama"
    assert field(cfg2, "timeout_seconds") is None


def test_detect_providers_uses_given_env(tmp_path, clean_cwd):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH | stat.S_IRUSR)

    env = {"PATH": str(bindir), "OPENAI_API_KEY": "k"}
    result = llm_endpoint.detect_providers(env=env, probe_ollama=False)

    by_name = {}
    for entry in result:
        by_name[field(entry, "provider")] = entry

    for name in ("claude-cli", "openai", "anthropic", "gemini", "ollama"):
        assert name in by_name, name

    assert field(by_name["claude-cli"], "available") is True
    assert field(by_name["openai"], "available") is True
    assert field(by_name["anthropic"], "available") is False
    assert field(by_name["gemini"], "available") is False
    assert field(by_name["ollama"], "available") is False
    assert field(by_name["openai"], "api_key_env") == "OPENAI_API_KEY"