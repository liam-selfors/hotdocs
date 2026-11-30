# R-VISION-003

**R-VISION-003** — Without a `backend`, the provider MUST be the one
  `resolve_provider(model, load_config())` returns. A provider not in
  `SUPPORTED_PROVIDERS` MUST return category `unsupported` with message
  `images are not supported for provider <provider>`, making no
  request. For `anthropic`, `openai` and `openai-compatible`, an
  `api_key_env` naming a variable that is unset or empty MUST return
  category `auth` with message `<api_key_env> is not set`, making no
  request. Each image is sent as the standard base64 of its bytes, in
  the order given, before one text part holding `prompt`.
