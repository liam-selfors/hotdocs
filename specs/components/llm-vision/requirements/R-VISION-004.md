# R-VISION-004

**R-VISION-004** — For `anthropic`, the request MUST be
  `POST <base_url>/v1/messages` with headers `x-api-key: <key>`,
  `anthropic-version: 2023-06-01` and `content-type: application/json`,
  and the JSON body
  `{"model": <resolved model>, "max_tokens": 4096, "messages": [{"role": "user", "content": [<one {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": <base64>}} per image>, {"type": "text", "text": <prompt>}]}]}`.
  The reply text is the `text` of every `content` block whose `type` is
  `"text"`, joined with nothing between them.
