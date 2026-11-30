# AC-VISION-002

Covers: R-VISION-002
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper and a backend callable that
  returns "looks fine"
When complete_with_images("judge this", [a.png], "anthropic:m",
  backend=<it>) is called
Then the result is exactly {"text": "looks fine", "model": "anthropic:m",
  "backend": "injected", "model_call_error": None} and the backend was
  called once with ("judge this", [a.png], "anthropic:m")

Given a backend raising urllib.error.HTTPError with code 429, and
  separately one raising TimeoutError
When complete_with_images is called the same way
Then the model_call_errors are {"category": "rate_limit", "message":
  "rate_limit from injected backend"} and {"category": "timeout",
  "message": "timeout from injected backend"}, and nothing was raised
```
