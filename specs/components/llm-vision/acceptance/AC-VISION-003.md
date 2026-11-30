# AC-VISION-003

Covers: R-VISION-003
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper, urlopen replaced as
  testing.md states, and ANTHROPIC_API_KEY deleted
When complete_with_images("p", [a.png], "ollama:llama3.2") is called,
  then complete_with_images("p", [a.png], "anthropic:m")
Then the first model_call_error is {"category": "unsupported",
  "message": "images are not supported for provider ollama"}, the second
  is {"category": "auth", "message": "ANTHROPIC_API_KEY is not set"},
  and urlopen was never called
```
