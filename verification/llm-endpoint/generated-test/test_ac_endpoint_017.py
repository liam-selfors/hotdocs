# hotdocs-criterion: sha256:93d209e6b070572c836fbcd82603005438bb033cc3cab08daf0c03dfc2a5dcd5
"""AC-ENDPOINT-017 (covers R-ENDPOINT-007).

A [llm] table with no `model` is valid: load_config returns model None and
every other entry as usual; resolve_provider applies those entries to a bare
name. A `model` that is given must be a string with a non-space character.
"""

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BASE_TABLE = (
    "[llm]\n"
    'provider = "claude-cli"\n'
    'auth = "login"\n'
    "timeout_seconds = 900\n"
)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return tmp_path


def write_config(directory, text):
    path = directory / "hotdocs.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_table_without_model_loads_with_model_none(isolated):
    cfg_dir = isolated / "cfg_none"
    cfg_dir.mkdir()
    path = write_config(cfg_dir, BASE_TABLE)

    config = llm_endpoint.load_config(path)

    assert config is not None
    assert field(config, "provider") == "claude-cli"
    assert field(config, "model") is None
    assert field(config, "auth") == "login"
    assert field(config, "timeout_seconds") == 900
    assert field(config, "base_url") is None
    assert field(config, "api_key_env") is None


def test_resolve_provider_applies_entries_to_bare_name(isolated):
    cfg_dir = isolated / "cfg_resolve"
    cfg_dir.mkdir()
    path = write_config(cfg_dir, BASE_TABLE)

    config = llm_endpoint.load_config(path)
    resolved = llm_endpoint.resolve_provider("some-model", config)

    assert field(resolved, "provider") == "claude-cli"
    assert field(resolved, "model") == "some-model"
    assert field(resolved, "auth") == "login"
    assert field(resolved, "timeout_seconds") == 900


@pytest.mark.parametrize(
    "model_line",
    ['model = ""\n', "model = 5\n"],
    ids=["empty-string", "integer"],
)
def test_invalid_model_raises_value_error(isolated, model_line):
    cfg_dir = isolated / "cfg_bad"
    cfg_dir.mkdir()
    path = write_config(cfg_dir, BASE_TABLE + model_line)

    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)

    assert "model" in str(excinfo.value)