# hotdocs-criterion: sha256:7559406e682853edff6fb4ad346ce4df1921ba2e7fe552dabd1b1df7420c7305
import os
import stat

import pytest

import llm_endpoint


ORIGINAL_TEXT = "[llm]\nprovider = \"openai\"\nmodel = \"m\"\n\n[other]\nkey = 1\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _raising_replace(*args, **kwargs):
    raise OSError("disk full")


def test_failed_replace_keeps_existing_file_and_leaves_no_temp(tmp_path, monkeypatch):
    target = tmp_path / "hotdocs.toml"
    original_bytes = ORIGINAL_TEXT.encode("utf-8")
    target.write_bytes(original_bytes)
    assert sorted(os.listdir(tmp_path)) == ["hotdocs.toml"]

    monkeypatch.setattr(os, "replace", _raising_replace)

    with pytest.raises(OSError):
        llm_endpoint.save_config(target, "ollama", "llama3.2")

    monkeypatch.undo()

    assert target.read_bytes() == original_bytes
    assert sorted(os.listdir(tmp_path)) == ["hotdocs.toml"]


def test_failed_replace_with_no_file_leaves_directory_empty(tmp_path, monkeypatch):
    target = tmp_path / "hotdocs.toml"
    assert os.listdir(tmp_path) == []

    monkeypatch.setattr(os, "replace", _raising_replace)

    with pytest.raises(OSError):
        llm_endpoint.save_config(target, "ollama", "llama3.2")

    monkeypatch.undo()

    assert os.listdir(tmp_path) == []
    assert not target.exists()


def test_successful_save_keeps_other_table_and_mode(tmp_path):
    target = tmp_path / "hotdocs.toml"
    target.write_bytes(ORIGINAL_TEXT.encode("utf-8"))
    os.chmod(target, 0o640)
    assert stat.S_IMODE(os.stat(target).st_mode) == 0o640

    llm_endpoint.save_config(target, "ollama", "llama3.2")

    config = llm_endpoint.load_config(target)
    assert config is not None
    assert field(config, "provider") == "ollama"
    assert field(config, "model") == "llama3.2"

    text = target.read_text(encoding="utf-8")
    assert "[other]\nkey = 1" in text

    assert stat.S_IMODE(os.stat(target).st_mode) == 0o640
    assert sorted(os.listdir(tmp_path)) == ["hotdocs.toml"]