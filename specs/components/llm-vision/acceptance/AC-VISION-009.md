# AC-VISION-009

Covers: R-VISION-007
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper and ANTHROPIC_API_KEY "k"
When complete_with_images("p", [a.png], "anthropic:m") is called with
  urlopen raising urllib.error.HTTPError with code 504, then with code
  408, then raising socket.timeout(), then with code 429
Then the model_call_errors are, in order, {"category": "timeout",
  "message": "timeout from anthropic HTTP 504"}, {"category": "timeout",
  "message": "timeout from anthropic HTTP 408"}, {"category": "timeout",
  "message": "timeout from anthropic"} and {"category": "rate_limit",
  "message": "rate_limit from anthropic HTTP 429"}
```
