# hotdocs-criterion: sha256:0fe26ff436960d4fa7148860aa76eee413946c02956664c6a0d983b8097d1324
import io
import urllib.error

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_endpoint_003_http_429_maps_to_rate_limit_without_retry(tmp_path, monkeypatch):
    # Keep the call log and any config discovery inside a fresh directory.
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    call_log = tmp_path / "backend_calls.log"

    def mock_backend(prompt, model, **params):
        with open(call_log, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        raise urllib.error.HTTPError(
            "https://example.invalid/v1/messages",
            429,
            "Too Many Requests",
            {},
            io.BytesIO(b'{"error": "vendor rate limit text"}'),
        )

    response = llm_endpoint.complete(
        "Say hello.",
        "anthropic:claude-sonnet-5",
        backend=mock_backend,
    )

    # The mock backend was called exactly once: no internal retry loop.
    assert call_log.is_file(), "the mock backend was never called"
    lines = [line for line in call_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1, "expected exactly one backend call, got " + repr(len(lines))

    # The failure is returned as structured data, not raised.
    assert field(response, "text") is None

    error = field(response, "model_call_error")
    assert error is not None
    assert not isinstance(error, bool), "model_call_error must be structured, not a boolean"
    category = field(error, "category")
    assert category == "rate_limit"