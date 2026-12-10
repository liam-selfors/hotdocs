# AC-VISION-008

Covers: R-VISION-006
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper and ANTHROPIC_API_KEY "k", and
  a scripted fake claude that prints
  {"type": "result", "subtype": "error", "is_error": true, "result": "Invalid API key"}
  and exits 1
When complete_with_images("p", [a.png], "claude-cli:opus-x",
  claude_command=<the fake>) is called
Then the fake's argv ends with "--bare" and the model_call_error is
  {"category": "auth", "message": "claude command failed (auth): ANTHROPIC_API_KEY is set, so claude used it instead of your claude.ai login; unset it, or set auth = \"login\" in hotdocs.toml's [llm] table"}

Given the same, but a config [llm] with provider "claude-cli", model
  "opus-x" and auth "login", and testing.md's default fake replying "ok"
When complete_with_images("p", [a.png], "opus-x", claude_command=<it>)
  is called
Then the fake's argv ends with "--safe-mode", it saw no
  ANTHROPIC_API_KEY (null), and the text is "ok"

Given a scripted fake printing two assistant events whose text blocks
  are "se" and "en", then a success result, and exiting 0
When complete_with_images("p", [a.png], "claude-cli:opus-x",
  claude_command=<it>) is called
Then the text is "seen"

Given a scripted fake printing nothing on standard output, the line
  "rate limit reached" on standard error, and exiting 2
When the same call is made
Then the model_call_error is {"category": "rate_limit", "message":
  "claude command failed (rate_limit): claude said: rate limit reached"}
```
