# R-VISION-005

**R-VISION-005** — For `openai` and `openai-compatible`, the request
  MUST be `POST <base_url>/chat/completions` with headers
  `Authorization: Bearer <key>` and `content-type: application/json`,
  and the JSON body
  `{"model": <resolved model>, "max_completion_tokens": 4096, "messages": [{"role": "user", "content": [<one {"type": "image_url", "image_url": {"url": "data:image/png;base64,<base64>"}} per image>, {"type": "text", "text": <prompt>}]}]}`.
  The reply text is `choices[0].message.content`.
