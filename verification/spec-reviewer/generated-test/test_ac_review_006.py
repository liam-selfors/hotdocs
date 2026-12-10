# hotdocs-criterion: sha256:77696289e175e5977ab0190b9db2857ee05ac0452512f42964ae3e8dce293ba3
"""AC-REVIEW-006: glossary_judge builds a judge that makes one complete() call
and parses {"conflicts": <bool>, "rationale": <str>} from the reply, else None."""

import spec_reviewer


def _make_backend(text=None, error=None):
    calls = []

    def backend(prompt, model, **params):
        calls.append({"prompt": prompt, "model": model, "params": params})
        if error is not None:
            return {
                "text": None,
                "model": model,
                "backend": "mock",
                "model_call_error": error,
            }
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend, calls


def test_judge_parses_reply_and_calls_backend_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    backend, calls = _make_backend(
        text='ok {"conflicts": true, "rationale": "narrower"}'
    )

    judge = spec_reviewer.glossary_judge("mock", backend)
    assert callable(judge)

    result = judge("Foo", "local meaning", "glossary meaning")

    assert result is not None
    assert tuple(result) == (True, "narrower")
    assert len(calls) == 1
    prompt = calls[0]["prompt"]
    assert isinstance(prompt, str)
    assert "Foo" in prompt
    assert "local meaning" in prompt
    assert "glossary meaning" in prompt


def test_judge_returns_none_for_reply_without_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    backend, calls = _make_backend(text="no json")

    judge = spec_reviewer.glossary_judge("mock", backend)
    result = judge("Foo", "local meaning", "glossary meaning")

    assert result is None
    assert len(calls) == 1


def test_judge_returns_none_for_non_bool_conflicts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    backend, calls = _make_backend(text='{"conflicts": "yes", "rationale": "r"}')

    judge = spec_reviewer.glossary_judge("mock", backend)
    result = judge("Foo", "local meaning", "glossary meaning")

    assert result is None
    assert len(calls) == 1


def test_judge_returns_none_for_model_call_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    backend, calls = _make_backend(
        error={"category": "timeout", "message": "the call timed out"}
    )

    judge = spec_reviewer.glossary_judge("mock", backend)
    result = judge("Foo", "local meaning", "glossary meaning")

    assert result is None
    assert len(calls) == 1