# AC-PROBE-011

Covers: R-PROBE-010
Kind: generated-test

The test source imports the fixture and calls it once; the code under
test is reached afterwards, so a passing probe shows the fixture ran.

```gherkin
Given a bundle whose fixtures is {"helper": "def two():\n    return 2\n"}
  and a test source "from hotdocs_fixtures.helper import two\n
  import foo\n\ndef test_x():\n    assert two() == 2\n    foo.run()\n",
  without the line break inside the quoted text
When probe(source, bundle, "foo") is called
Then ok is true and no finding has kind "unknown_import"

Given the same source and a bundle whose fixtures is {}
When probe(source, bundle, "foo") is called
Then there is an unknown_import finding whose message contains
  "hotdocs_fixtures"
```
