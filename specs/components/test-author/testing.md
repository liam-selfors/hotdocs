# Testing test-author

All `kind: generated-test` (`D43`), with an injected mock model.

`llm_backend` is the seam every `AC-AUTHOR-*` mock uses (`D57`).

**The mock model.** `llm-endpoint` calls it as `backend(prompt, model,
**params)`: `prompt` and `model` by position, `model` exactly the string
`author_test` got, and any other parameter by keyword, so a mock that
takes `*args, **kwargs` sees two positional arguments and no keyword. It
returns `{"text": <the reply>, "model": model, "backend": "mock",
"model_call_error": None}`. A mock that "raises a network error" raises
`ConnectionError("down")`; `llm-endpoint` catches it and hands
`author_test` a `model_call_error` with category `"network"`, so
`author_test` returns and never raises.

**The bundle.** Besides a dict, a bundle may be a plain object, such as a
`types.SimpleNamespace` with the same names as attributes; a name it
lacks reads as a key a dict lacks.

**The CLI stub.** It returns `test_author.TestAuthoringResult(...)` with
every field of `interface/data/TestAuthoringResult.md` set, `file` and
`model_call_error` plain dicts or `None`.

**The test-probe stand-in.** A criterion plants it as `test-author-fixtures.md` says. Its `ok` is `True` with
`findings` `[]` unless the criterion says otherwise; its one error
finding, where the criterion doesn't give it, is `{"kind":
"undefined_name", "severity": "error", "line": 1, "message": "undefined
name 'x'"}`, and `to_dict()` returns `{"ok": ..., "findings": ...}`.
