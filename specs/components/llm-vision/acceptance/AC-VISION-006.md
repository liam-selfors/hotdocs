# AC-VISION-006

Covers: R-VISION-006
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper, testing.md's fake claude
  replying "seen", and ANTHROPIC_API_KEY deleted
When complete_with_images("judge", [a.png], "claude-cli:opus-x",
  claude_command=<the fake>) is called
Then the fake's argv after its own path is exactly ["-p", "--model",
  "opus-x", "--tools", "", "--input-format", "stream-json",
  "--output-format", "stream-json", "--verbose", "--safe-mode"], its
  standard input is exactly one line, the JSON {"type": "user",
  "message": {"role": "user", "content": [{"type": "image", "source":
  {"type": "base64", "media_type": "image/png", "data": <base64 of
  a.png>}}, {"type": "text", "text": "judge"}]}} followed by "\n", and
  the result's text is "seen" with backend "claude-cli"
```
