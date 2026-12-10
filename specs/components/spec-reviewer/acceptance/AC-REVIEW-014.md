# AC-REVIEW-014

Covers: R-REVIEW-012
Kind: generated-test

```gherkin
Given testing.md's synthetic corpus with a second criterion AC-FOO-002
  covering R-FOO-001, written like AC-FOO-001, and a mock llm_backend
  that, for a prompt holding "AC-FOO-001", replies '{"writable": false,
  "gaps": [{"kind": "contradiction", "missing": "two vs three",
  "proposed_text": "p", "target_file": "t"}]}' and for any other prompt
  replies '{"writable": true, "gaps": []}'
When check(["comp-foo"], repo_root, model="mock", llm_backend=backend)
  runs, and then open_contradictions("comp-foo", repo_root) is called
Then the second call returns [{"criterion_id": "AC-FOO-001", "missing":
  "two vs three"}] and the backend received no further prompt

Given the same, but after check runs, AC-FOO-001's Then line gains one
  more word
When open_contradictions("comp-foo", repo_root) is called
Then it returns []
```
