# hotdocs-criterion: sha256:d04f71b6571c6426bb9f928af6d6229105c1da76b172d25180aa7fbf51776e28
"""AC-ENDPOINT-001: an identifier that resolves to no usable provider fails
immediately with ModelResolutionError, before any call is attempted."""

import os
import stat
import sys
import urllib.request

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    """Fresh cwd, no VAR_HOTDOCS_CONFIG, and tripwires on every way out."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)
    monkeypatch.chdir(work)

    # Tripwire 1: any HTTP request is recorded and refused.
    http_log = tmp_path / "http_calls.log"

    def fake_urlopen(request, *args, **kwargs):
        url = getattr(request, "full_url", request)
        with open(http_log, "a") as fh:
            fh.write(str(url) + "\n")
        raise AssertionError("an HTTP call was attempted: " + str(url))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    # Tripwire 2: a fake `claude` command first on PATH records any run.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    claude_log = tmp_path / "claude_calls.log"
    script = (
        "#!" + sys.executable + "\n"
        "import sys\n"
        "with open(" + repr(str(claude_log)) + ", 'a') as fh:\n"
        "    fh.write(repr(sys.argv) + '\\n')\n"
        "sys.exit(1)\n"
    )
    claude = bin_dir / "claude"
    claude.write_text(script)
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))

    return {"work": work, "http_log": http_log, "claude_log": claude_log}


def assert_no_call_attempted(env):
    assert not env["http_log"].exists(), (
        "HTTP call attempted: " + env["http_log"].read_text()
    )
    assert not env["claude_log"].exists(), (
        "claude command run: " + env["claude_log"].read_text()
    )


def test_unconfigured_non_claude_bare_name_raises_usage_error(isolated):
    assert not (isolated["work"] / "hotdocs.toml").exists()

    with pytest.raises(llm_endpoint.ModelResolutionError):
        llm_endpoint.complete("hello", "gpt-5")

    assert_no_call_attempted(isolated)


def test_openai_compatible_without_base_url_raises_usage_error(isolated):
    (isolated["work"] / "hotdocs.toml").write_text(
        "[llm]\n"
        'provider = "openai-compatible"\n'
        'model = "local-model"\n'
    )

    with pytest.raises(llm_endpoint.ModelResolutionError):
        llm_endpoint.complete("hello", "local-model")

    assert_no_call_attempted(isolated)


def test_invalid_hotdocs_toml_raises_same_usage_error(isolated):
    (isolated["work"] / "hotdocs.toml").write_text(
        "[llm\n"
        "provider = = not valid toml\n"
    )

    with pytest.raises(llm_endpoint.ModelResolutionError):
        llm_endpoint.complete("hello", "local-model")

    assert_no_call_attempted(isolated)