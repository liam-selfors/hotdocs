# hotdocs-criterion: sha256:f8571118fbc635b9ec76a7af9c899770589575df7af070af06669214c74f5b20
import spec_reviewer


def make_backend(reply_text=None, error=None):
    calls = []

    def backend(prompt, model, **params):
        calls.append({"prompt": prompt, "model": model, "params": dict(params)})
        if error is not None:
            return {
                "text": None,
                "model": model,
                "backend": "mock",
                "model_call_error": error,
            }
        return {
            "text": reply_text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend, calls


def test_judge_parses_reply_and_makes_one_call_with_all_texts():
    backend, calls = make_backend('ok {"conflicts": true, "rationale": "narrower"}')
    judge = spec_reviewer.glossary_judge("mock", backend)
    assert callable(judge)

    result = judge("Foo", "local meaning", "glossary meaning")

    assert result is not None
    assert tuple(result) == (True, "narrower")
    assert result[0] is True
    assert result[1] == "narrower"

    assert len(calls) == 1
    prompt = calls[0]["prompt"]
    assert isinstance(prompt, str)
    assert "Foo" in prompt
    assert "local meaning" in prompt
    assert "glossary meaning" in prompt


def test_judge_returns_none_for_reply_without_json():
    backend, calls = make_backend("no json")
    judge = spec_reviewer.glossary_judge("mock", backend)
    assert judge("Foo", "local meaning", "glossary meaning") is None
    assert len(calls) == 1


def test_judge_returns_none_for_non_bool_conflicts():
    backend, calls = make_backend('{"conflicts": "yes", "rationale": "r"}')
    judge = spec_reviewer.glossary_judge("mock", backend)
    assert judge("Foo", "local meaning", "glossary meaning") is None
    assert len(calls) == 1


def test_judge_returns_none_for_model_call_error():
    backend, calls = make_backend(
        error={"category": "timeout", "message": "timeout"}
    )
    judge = spec_reviewer.glossary_judge("mock", backend)
    assert judge("Foo", "local meaning", "glossary meaning") is None
    assert len(calls) == 1