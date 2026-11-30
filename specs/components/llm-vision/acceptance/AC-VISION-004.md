# AC-VISION-004

Covers: R-VISION-004
Kind: generated-test

```gherkin
Given a.png and b.png from testing.md's png helper (b.png with rgb
  (10, 200, 10)), ANTHROPIC_API_KEY "k", and urlopen replaced to reply
  {"content": [{"type": "text", "text": "pa"}, {"type": "tool_use"},
  {"type": "text", "text": "ss"}]}
When complete_with_images("judge", [a.png, b.png], "anthropic:m") is
  called
Then one request was made to "https://api.anthropic.com/v1/messages"
  with headers x-api-key "k", anthropic-version "2023-06-01" and
  content-type "application/json", its body is exactly {"model": "m",
  "max_tokens": 4096, "messages": [{"role": "user", "content": [
  {"type": "image", "source": {"type": "base64", "media_type":
  "image/png", "data": <base64 of a.png>}}, {"type": "image", "source":
  {"type": "base64", "media_type": "image/png", "data": <base64 of
  b.png>}}, {"type": "text", "text": "judge"}]}]}, and the result's
  text is "pass" with backend "anthropic"
```
