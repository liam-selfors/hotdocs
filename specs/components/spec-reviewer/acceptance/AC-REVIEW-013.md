# AC-REVIEW-013

Covers: R-REVIEW-011
Kind: generated-test

```gherkin
Given testing.md's synthetic corpus and a mock llm_backend that records
  each prompt and, for a prompt holding "AC-FOO-001", replies
  '{"writable": false, "gaps": [{"kind": "guess", "missing": "m",
  "proposed_text": "p", "target_file": "t"}]}'
When check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
  is called twice
Then exactly one recorded prompt holds "AC-FOO-001"; both reports'
  gaps are [{"criterion_id": "AC-FOO-001", "kind": "guess", "missing":
  "m", "proposed_text": "p", "target_file": "t"}] and writable
  {"AC-FOO-001": False}; the first report's cached is [] and the
  second's is ["AC-FOO-001"]; and
  <repo_root>/.hotdocs/spec-check/AC-FOO-001.json is a JSON object whose
  model is "mock", writable is false, and key starts "sha256:"

Given the same, but between the two calls R-FOO-001's file gains one
  more sentence
When check is called twice
Then exactly two recorded prompts hold "AC-FOO-001"

Given the same as the first, but the second call passes fresh=True
When check is called twice
Then exactly two recorded prompts hold "AC-FOO-001" and the second
  report's cached is []
```
