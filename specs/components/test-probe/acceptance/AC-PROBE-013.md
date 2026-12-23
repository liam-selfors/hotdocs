# AC-PROBE-013

Covers: R-PROBE-001
Kind: generated-test

```gherkin
Given a test source built in the test as "x = '" + chr(0xD800) + "'\n",
  holding a lone surrogate itself rather than as an escape, so that
  ast.parse raises UnicodeEncodeError
When probe(source, bundle, "foo") is called
Then it returns without raising, ok is false, tests_run is 0, and
  findings is exactly one syntax_error with line 1 and a message
  starting "UnicodeEncodeError: "
```
