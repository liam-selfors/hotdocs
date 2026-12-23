# AC-PROBE-012

Covers: R-PROBE-004
Kind: generated-test

Each test source below is built in the test with escapes, so the test
file itself holds only ASCII.

```gherkin
Given a bundle whose dependency_interfaces is
  {"comp-bar": "bar_get(key: str) -> str"} and a test source whose test
  asserts that "\ud800" (a lone surrogate) and "a\x00b" (a null byte)
  are str, written as escapes in its own string literals, and that also
  holds the string literal "def bar_get(a, b):\n    return a\n"
When probe(source, bundle, "foo") is called
Then it returns without raising, and its findings include exactly one
  fake_signature_mismatch, for bar_get

```
