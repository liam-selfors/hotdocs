# AC-GEN-013

Covers: R-GEN-012
Kind: generated-test

```gherkin
Given a cold-mode SpecBundle, retry_feedback=["R-FOO-003"], and a mock
  model that records what it was sent
When generate is called with these inputs
Then the mock model's recorded input contains retry_feedback as a
  distinctly labeled section, "## RETRY_FEEDBACK", whose only line
  starting "- " is "- R-FOO-003"; every other section from "## SPEC" on is
  the same as in the prompt of a call without retry_feedback; and the
  resulting GenerationResult's retry_feedback field echoes ["R-FOO-003"]

Given the same, with retry_feedback=["R-FOO-003", "interface drift: run(a) is documented, but gen/foo/foo.py defines run(a, b)"]
When generate is called with these inputs
Then the RETRY_FEEDBACK section's last two lines are "- R-FOO-003" and
  "- interface drift: run(a) is documented, but gen/foo/foo.py defines run(a, b)",
  and the GenerationResult's retry_feedback echoes both entries
```
