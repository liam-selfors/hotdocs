# AC-ENDPOINT-016

Covers: R-ENDPOINT-003
Kind: generated-test

```gherkin
Given ANTHROPIC_API_KEY set to "sk-test-77", a hotdocs.toml whose [llm]
  table is provider "claude-cli", model "m" and auth "key", and the
  claude command replaced by a recorder that prints a blank line and
  then "invalid api key sk-test-77 rejected" to stderr and exits 1
When complete("hi", "m") is called
Then model_call_error is {"category": "auth", "message": "claude command failed (auth): claude said: invalid api key [redacted] rejected"}

Given the same with a recorder that prints to stderr one line made of
  "network down" immediately followed by 300 "x" characters, and exits 1
When complete("hi", "m") is called
Then model_call_error's category is "network" and its message is
  "claude command failed (network): claude said: network down" followed
  by 188 "x" characters

Given the same with a recorder that prints a result event whose
  is_error is true and whose result is "Overloaded, retry later" and
  exits 1
When complete("hi", "m") is called
Then model_call_error is {"category": "network", "message": "claude command failed (network): claude said: Overloaded, retry later"}
```
