# AC-REVIEW-012

Covers: R-REVIEW-010
Kind: generated-test

```gherkin
Given testing.md's synthetic corpus with a second criterion AC-FOO-002
  covering R-FOO-001, written like AC-FOO-001, and a stand-in
  llm-endpoint at <repo_root>/gen/llm-endpoint/llm_endpoint.py whose
  complete(prompt, model, backend=None, **params) appends each prompt
  to a module-level list PROMPTS and, for a prompt holding "AC-FOO-",
  returns {"text": None, "model": model, "backend": "mock",
  "model_call_error": {"category": "auth", "message": "claude command
  failed (auth)"}}, and otherwise returns {"text": '{"conflicts":
  false, "rationale": "ok"}', "model": model, "backend": "mock",
  "model_call_error": None}
When check(["comp-foo"], repo_root, model="mock") runs, and then
  main(["comp-foo", "--model=mock", "--repo-root", <repo_root>]) runs
Then during check, the prompts holding "AC-FOO-" number exactly one;
  check's findings with kind "model_call_error" are exactly one,
  criterion_id "AC-FOO-001", token "", message "the model could not be
  called (auth): claude command failed (auth)"; no finding has kind
  "model_unparseable"; writable is {"AC-FOO-001": None, "AC-FOO-002":
  None}; and main returns 1
```
