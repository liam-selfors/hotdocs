```json
{"text": "pass", "model": "anthropic:claude-opus-5-5", "backend": "anthropic", "model_call_error": null}
```

A plain `dict` with exactly these four keys. Exactly one of `text` and
`model_call_error` is not `null`.

- `text`: the reply text.
- `model`: the model string exactly as the caller passed it.
- `backend`: the resolved provider; `"injected"` with a `backend`
  callable; `null` when the call failed before resolution
  (`R-VISION-001`).
- `model_call_error`: `{"category", "message"}`, `category` one of
  `network`, `auth`, `rate_limit`, `timeout`, `unsupported`,
  `invalid_request`.
