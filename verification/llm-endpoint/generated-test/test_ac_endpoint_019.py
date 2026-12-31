# hotdocs-criterion: sha256:8c82f2481ca6dea60bc517695ccaa5bf2a38c22301b4b13e23ac91adb4544a52
import os
from pathlib import Path

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_endpoint_019_save_through_symlink_keeps_link(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)

    real_dir = tmp_path / "real"
    project_dir = tmp_path / "project"
    real_dir.mkdir()
    project_dir.mkdir()

    shared = real_dir / "shared.toml"
    shared.write_text('[llm]\nprovider = "openai"\nmodel = "m"\n')

    link = project_dir / "hotdocs.toml"
    os.symlink("../real/shared.toml", link)
    assert link.is_symlink()

    llm_endpoint.save_config(link, "ollama", "llama3.2")

    # The link stays a link with its exact target text.
    assert link.is_symlink()
    assert os.readlink(link) == "../real/shared.toml"

    # The file the link names was replaced with the new provider and model.
    assert shared.is_file()
    assert not shared.is_symlink()
    config = llm_endpoint.load_config(shared)
    assert config is not None
    assert field(config, "provider") == "ollama"
    assert field(config, "model") == "llama3.2"

    # No temporary file left in either directory.
    real_entries = sorted(p.name for p in real_dir.iterdir())
    project_entries = sorted(p.name for p in project_dir.iterdir())
    assert real_entries == ["shared.toml"], real_entries
    assert project_entries == ["hotdocs.toml"], project_entries