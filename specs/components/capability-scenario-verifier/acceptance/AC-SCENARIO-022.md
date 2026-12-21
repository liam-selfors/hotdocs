# AC-SCENARIO-022

Covers: R-SCENARIO-009
Kind: generated-test

P-X has one realizing component and one compiled scenario CS-X-001. A
fake `criterion_compiler` module at
`<repo_root>/pipeline/criterion-compiler/criterion_compiler.py` has a
class `ParsedCriterion` accepting `criterion_id`, `covers`, `kind`,
`gherkin` and `file` keywords, and `compile_criterion(parsed,
surface=None)`.

```gherkin
Given compile_criterion returning {"status": "compiled", "source": "def
  test_x():\n    assert True\n"} and a committed
  verification/capabilities/P-X/compiled/test_cs_x_001.py holding "# old"
When rerun_capability_scenarios("P-X", repo_root) is called
Then CS-X-001 is "pass", overall is "pass" and that file still holds
  "# old"

Given the source is "def test_x():\n    assert False\n"
When it is called
Then CS-X-001 is "fail"

Given the planted python adapter's provision reports ok False
When it is called
Then CS-X-001 is "fail" with "environment": true
```
