# hotdocs-criterion: sha256:ce714ba2d22c3d9143ef3646c66f2b2a54fcfe9cecde4292209cad3fa681e642
"""AC-ENDPOINT-002: complete() with an injected mock backend returning "hello".

Given an injected mock Anthropic backend configured to return "hello"
  for any prompt
When complete() is called with that prompt and model="claude-sonnet-5"
Then the returned ModelResponse has text "hello", model "claude-sonnet-5",
  and model_call_error null
"""

import json

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_endpoint_002(tmp_path, monkeypatch):
    # Isolate config discovery and the call log from the real repo.
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    monkeypatch.delenv("VAR_HOTDOCS_CONFIG", raising=False)

    call_log = tmp_path / "mock_calls.log"

    def mock_anthropic_backend(prompt, model, **params):
        with open(call_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"prompt": prompt, "model": model}) + "\n")
        return {
            "text": "hello",
            "model": model,
            "backend": "mock-anthropic",
            "model_call_error": None,
        }

    prompt = "Say something, anything."
    response = llm_endpoint.complete(
        prompt, model="claude-sonnet-5", backend=mock_anthropic_backend
    )

    # The injected mock was actually used.
    assert call_log.is_file(), "injected backend was never called"
    lines = [l for l in call_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["prompt"] == prompt

    # Then clause.
    assert field(response, "text") == "hello"
    assert field(response, "model") == "claude-sonnet-5"
    assert field(response, "model_call_error") is None