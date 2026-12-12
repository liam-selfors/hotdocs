# AC-GATE-015

Covers: R-GATE-014
Kind: generated-test

```gherkin
Given a provenance miss with reason "no manifest" and a stand-in
  spec-reviewer at <repo_root>/gen/spec-reviewer/spec_reviewer.py whose
  open_contradictions returns [{"criterion_id": "AC-FOO-001",
  "missing": "two vs three"}]
When run_component_gates("comp-foo", repo_root, "m") is called
Then blocked is true, block_reason is "spec_contradiction",
  contradictions is that list, and assemble, run_attempts, verify, both
  scans and write_provenance were never called

When main(["generate", "comp-foo", "--model=m", "--repo-root",
  <repo_root>]) runs with the same stand-ins
Then it returns 1 and prints text containing "spec_contradiction" and
  "AC-FOO-001: contradiction: two vs three"

When run_component_gates("comp-foo", repo_root, "m", allow_gaps=True)
  is called
Then run_attempts was called once and contradictions is that list

Given the stand-in open_contradictions raises RuntimeError("x")
When run_component_gates("comp-foo", repo_root, "m") is called
Then run_attempts was called once and contradictions is []
```
