# hotdocs-criterion: sha256:a11fbd5e9f82cae230fd6624380a4b552bb21f34e2e69872c289bbd630e005d1
"""AC-ENDPOINT-007: hotdocs.toml discovery, validation and save_config."""

import os

import pytest

import llm_endpoint

try:
    import tomllib
except ImportError:  # pragma: no cover
    tomllib = None


ENV_NAME = "VAR_HOTDOCS_CONFIG"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


FIRST = (
    "[llm]\n"
    + "provider = " + '"openai"' + "\n"
    + "model = " + '"gpt-6-astra"' + "\n"
    + "timeout_seconds = 600\n"
)

SECOND = (
    "[llm]\n"
    + "provider = " + '"anthropic"' + "\n"
    + "model = " + '"claude-sonnet-5"' + "\n"
    + "timeout_seconds = 900\n"
)


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_NAME, raising=False)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    return tmp_path


def test_discovery_current_dir_then_named_then_none(workdir, monkeypatch):
    cwd = workdir / "cwd"
    write(cwd / "hotdocs.toml", FIRST)

    first = llm_endpoint.load_config()
    assert first is not None
    assert field(first, "provider") == "openai"
    assert field(first, "model") == "gpt-6-astra"
    assert field(first, "timeout_seconds") == 600
    assert field(first, "base_url") is None
    assert field(first, "api_key_env") is None
    assert field(first, "auth") is None

    named = write(workdir / "elsewhere" / "named.toml", SECOND)
    monkeypatch.setenv(ENV_NAME, str(named))
    second = llm_endpoint.load_config()
    assert second is not None
    assert field(second, "provider") == "anthropic"
    assert field(second, "model") == "claude-sonnet-5"
    assert field(second, "timeout_seconds") == 900

    # Neither: no variable, no file in the current directory.
    monkeypatch.delenv(ENV_NAME, raising=False)
    (cwd / "hotdocs.toml").unlink()
    assert llm_endpoint.load_config() is None


def test_named_file_missing_raises(workdir, monkeypatch):
    missing = workdir / "does-not-exist" / "hotdocs.toml"
    monkeypatch.setenv(ENV_NAME, str(missing))
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


INVALID_CASES = [
    (
        "unknown_entry",
        "[llm]\nprovider = \"openai\"\nmodel = \"gpt-6-astra\"\nfrobnicate = \"x\"\n",
        ["frobnicate"],
    ),
    (
        "api_key_entry",
        "[llm]\nprovider = \"openai\"\nmodel = \"gpt-6-astra\"\napi_key = \"sk-abc123secretvalue\"\n",
        ["must never hold a secret"],
    ),
    (
        "unknown_provider",
        "[llm]\nprovider = \"bogus-provider\"\nmodel = \"m\"\n",
        ["bogus-provider", "provider"],
    ),
    (
        "no_model",
        "[llm]\nprovider = \"openai\"\n",
        ["model"],
    ),
    (
        "timeout_too_low",
        "[llm]\nprovider = \"openai\"\nmodel = \"gpt-6-astra\"\ntimeout_seconds = 120\n",
        ["timeout_seconds", "timeout", "120", "300"],
    ),
    (
        "claude_cli_base_url",
        "[llm]\nprovider = \"claude-cli\"\nmodel = \"claude-sonnet-5\"\nbase_url = \"https://example.invalid\"\n",
        ["base_url"],
    ),
]


@pytest.mark.parametrize(
    "name,text,markers", INVALID_CASES, ids=[c[0] for c in INVALID_CASES]
)
def test_invalid_tables_raise_naming_problem(workdir, monkeypatch, name, text, markers):
    path = write(workdir / "cfg" / (name + ".toml"), text)

    with pytest.raises(ValueError) as excinfo:
        llm_endpoint.load_config(path)
    message = str(excinfo.value)
    assert any(m in message for m in markers), message
    if name == "api_key_entry":
        assert "must never hold a secret" in message
        assert "sk-abc123secretvalue" not in message

    # Discovered through the current directory as well.
    write(workdir / "cwd" / "hotdocs.toml", text)
    with pytest.raises(ValueError):
        llm_endpoint.load_config()


def _parse(text):
    assert tomllib is not None, "tomllib required"
    return tomllib.loads(text)


def test_save_config_replaces_llm_keeps_other(workdir, monkeypatch):
    secret = "sk-ant-verysecretvalue-0123456789"
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)

    other_block = (
        "[other]\n"
        + "name = " + repr("keep-me").replace("'", '"') + "\n"
        + "count = 3\n"
    )
    original = FIRST + "\n" + other_block
    path = write(workdir / "proj" / "hotdocs.toml", original)
    other_before = _parse(original)["other"]

    llm_endpoint.save_config(
        path,
        "anthropic",
        "claude-sonnet-5",
        api_key_env="ANTHROPIC_API_KEY",
        timeout_seconds=600,
    )

    text = path.read_text(encoding="utf-8")
    data = _parse(text)

    assert data["llm"]["provider"] == "anthropic"
    assert data["llm"]["model"] == "claude-sonnet-5"
    assert data["other"] == other_before

    loaded = llm_endpoint.load_config(path)
    assert field(loaded, "provider") == "anthropic"
    assert field(loaded, "model") == "claude-sonnet-5"

    # Never a secret.
    assert secret not in text
    for key in data["llm"]:
        assert key not in ("api_key", "token", "password", "secret"), key