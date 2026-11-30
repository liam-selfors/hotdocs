# R-LOOP-006

**R-LOOP-006** — `make_closures(model, seed, repo_root, llm_backend)` MUST
  return `(test_author, judge)`. `test_author(bundle)` calls
  `author_test(bundle, model, seed=seed, repo_root=repo_root,
  llm_backend=llm_backend)` and returns its result. `judge(bundle)` makes
  exactly one `complete` call whose prompt contains the bundle's
  `criterion_text`, `requirement_text` and `interface` and the full text
  of every file under `<repo_root>/gen/<slug>/` (skipping `__pycache__`),
  and asks for JSON `{"result": "pass" | "fail", "rationale": "..."}`; a
  reply wrapped in a Markdown code fence is unwrapped first, and it
  returns that `{result, rationale}`. A `model_call_error`, unparseable
  text, or a `result` other than `"pass"` or `"fail"` returns
  `{"result": "fail", "rationale": "judge unavailable: <reason>"}`,
  never a pass and never raised.

  A bundle whose `criterion_text` has a line starting `Screenshots:` is
  a screenshot judgment (`D396`): the ids after the colon, split on `,`
  and stripped, name the criteria whose pages it judges, and its images
  are, for each id in that order, the sorted `*.png` files under
  `<repo_root>/.hotdocs/screenshots/<slug>/test_<id lowercased, - as _>/`.
  `judge` then makes exactly one `llm-vision`
  `complete_with_images(prompt, images, model, repo_root=repo_root)`
  call, and no `complete` call, its prompt holding the criterion's and
  requirement's text, the line
  `Judge only what these screenshots show; they are the pages the named criteria left open.`
  and the same JSON request; the reply is read as above. No image found
  returns `{"result": "fail", "rationale": "judge unavailable: no screenshots for <ids joined by ", ">"}`
  without a call.
