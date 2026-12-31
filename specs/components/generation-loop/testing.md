Uses: `specs/architecture/stand-in-shapes.md`

# Testing generation-loop

All are `kind: generated-test`, with stand-ins for every dependency.

Test fixtures: each dependency is a stand-in module at
`<repo_root>/gen/<slug>/<module>.py` (`generator/generator.py`,
`agentic-generator/agentic_generator.py`, `surface-checker/surface_checker.py`,
`verifier-orchestrator/verifier_orchestrator.py`, `test-author/test_author.py`,
`llm-endpoint/llm_endpoint.py`, `llm-vision/llm_vision.py`) providing the names above and recording
each call, with its arguments, to a file.

What a stand-in returns:

- `generate` and `generate_agentic`: the `generation_result` of **A loop
  result**, with `component_id` the one asked for and the criterion's
  values. A result with a `model_call_error` or a `refused` has `files`
  `{}`; a `model_call_error` is `{"category": <the criterion's>,
  "message": "m"}`. "Returning files" without naming them is
  `{"widget.py": "X = 1"}`.
- `check_surface`: `{"ok": True, "findings": []}`; one that fails has
  `ok` `False` and `findings` `[{"kind": "import_error", "message":
  "m"}]`.
- `verify`: **V** with the criterion's values. A criterion entry has the
  keys the criterion gives and, where it doesn't give them, `id`
  `"AC-W-<n>"` for a `covers` of `"R-W-<n>"`, `kind` `"generated-test"`,
  and for a failed one `failure_detail` `None`, never the shared
  document's filled one: two equal details would make the failure a
  repeat, which the criterion would then have said.
- `commit_cache` and `author_test`: `commit_cache` returns `None`;
  `author_test` returns a dict the test names, which the closure hands
  back unread.
- `complete`: `{"text": <the reply>, "model": "m", "backend":
  "injected", "model_call_error": None}`; with an error, `text` is `None`
  and `model_call_error` `{"category": "network", "message": "m"}`.

A stand-in returns its results as objects of its own, such as
`types.SimpleNamespace`, or as dicts; the loop reads both. A
`repo_root` has no `verification/` directory unless the criterion names
one. `bundle` is any mapping, such as `{"component_id": "comp-widget"}`.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, never from mixed
digits, repeated or not: the repository's secret scan reads such a
literal as a secret. The hash of planted bytes is computed from them.
