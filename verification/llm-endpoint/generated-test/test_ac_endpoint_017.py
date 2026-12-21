# hotdocs-criterion: sha256:590d3eb724f23f7a2179a0043b13f3975f1bd9eadf3bc8988dd22aa6d44bb4a8
"""AC-ENDPOINT-017 (covers R-ENDPOINT-007).

A [llm] table with no `model` is valid: load_config returns model None and
the other entries as usual, and resolve_provider applies those entries to a
bare model name. A `model` that is given must be a string with a non-space
character: "" and 5 are each rejected with a ValueError naming "model".
"""

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BASE_TABLE = (
    "[llm]\n"
    + "provider = " + '"claude-cli"' + "\n"
    + "auth = " + '"login"' + "\n"
    + "timeout_seconds = 900\n"
)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    # Discovery reads VAR_HOTDOCS_CONFIG and the current directory; unset the
    # one and use a fresh other, so only the explicit path matters.
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    workdir = tmp_path / "cwd"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    return tmp_path


def write_config(directory, name, text):
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


def test_table_without_model_loads_with_model_none(isolated):
    path = write_config(isolated, "hotdocs.toml", BASE_TABLE)

    config = llm_endpoint.load_config(path)

    assert config is not None
    assert field(config, "provider") == "claude-cli"
    assert field(config, "model") is None
    assert field(config, "auth") == "login"
    assert field(config, "timeout_seconds") == 900
    assert field(config, "base_url") is None
    assert field(config, "api_key_env") is None


def test_resolve_provider_applies_modelless_config_to_bare_name(isolated):
    path = write_config(isolated, "hotdocs.toml", BASE_TABLE)
    config = llm_endpoint.load_config(path)

    resolved = llm_endpoint.resolve_provider("some-model", config)

    assert field(resolved, "provider") == "claude-cli"
    assert field(resolved, "model") == "some-model"
    assert field(resolved, "auth") == "login"
    assert field(resolved, "timeout_seconds") == 900


@pytest.mark.parametrize(
    "model_line",
    [
        "model = " + '""' + "\n",
        "model = 5\n",
    ],
    ids=["empty-string", "integer"],
)
def test_invalid_given_model_is_rejected(isolated, model_line):
    path = write_config(isolated, "hotdocs.toml", BASE_TABLE + model_line)

    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)

    assert "model" in str(excinfo.value)