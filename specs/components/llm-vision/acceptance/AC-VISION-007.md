# AC-VISION-007

Covers: R-VISION-007
Kind: generated-test

```gherkin
Given a.png from testing.md's png helper and ANTHROPIC_API_KEY "k"
When complete_with_images("p", [a.png], "anthropic:m") is called with
  urlopen raising urllib.error.HTTPError with code 401, then raising
  urllib.error.URLError("refused"), then replying {"unexpected": 1}
Then the model_call_errors are, in order, {"category": "auth",
  "message": "auth from anthropic HTTP 401"}, {"category": "network",
  "message": "network from anthropic"} and {"category": "network",
  "message": "unexpected reply from anthropic"}; nothing was raised,
  urlopen was called once per call, and tmp_path holds only a.png
```
