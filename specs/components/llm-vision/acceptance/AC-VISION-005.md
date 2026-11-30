# AC-VISION-005

Covers: R-VISION-005
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper, OPENAI_API_KEY "k", and
  urlopen replaced to reply {"choices": [{"message": {"content": "ok"}}]}
When complete_with_images("judge", [a.png], "openai:gpt-x") is called
Then one request was made to "https://api.openai.com/v1/chat/completions"
  with headers Authorization "Bearer k" and content-type
  "application/json", its body is exactly {"model": "gpt-x",
  "max_completion_tokens": 4096, "messages": [{"role": "user",
  "content": [{"type": "image_url", "image_url": {"url":
  "data:image/png;base64,<base64 of a.png>"}}, {"type": "text", "text":
  "judge"}]}]}, and the result is exactly {"text": "ok", "model":
  "openai:gpt-x", "backend": "openai", "model_call_error": None}
```
