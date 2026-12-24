# AC-VERIFY-040

Covers: R-VERIFY-021
Kind: generated-test

```gherkin
Given a component "comp-foo" whose run environment prepares ok, with two
  generated-test criteria AC-FOO-001 and AC-FOO-002 in files
  AC-FOO-001.md and AC-FOO-002.md, and a stand-in test-supply planted at
  gen/test-supply/test_supply.py, with a discard that does nothing, whose
  supply raises UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")
  for AC-FOO-001 and, for AC-FOO-002, returns an object with the
  SuppliedTest fields as attributes for a sound test file that passes,
  and a stand-in mutation-scorer planted at
  gen/mutation-scorer/mutation_scorer.py whose score records its tests
  argument and returns an object with the MutationResult fields as
  attributes
When verify("comp-foo", repo_root) is called
Then it returns a report without raising, whose component_id is
  "comp-foo" and overall "fail"
And AC-FOO-001 is "fail" with failure_origin "environment" and
  failure_detail.message
  "specs/components/foo/acceptance/AC-FOO-001.md: UnicodeEncodeError: " followed by
  the exception's str(), expected and actual null
And AC-FOO-002 is "pass", and mutation-scorer's score is given only its
  test

Given the same component with a stand-in supply that raises
  KeyboardInterrupt for AC-FOO-001
When verify("comp-foo", repo_root) is called
Then KeyboardInterrupt propagates out of verify
```
