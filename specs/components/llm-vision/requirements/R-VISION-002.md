# R-VISION-002

**R-VISION-002** — With a `backend` callable, `complete_with_images` MUST
  call it once, positionally, as `backend(prompt, images, model)`, and
  return its string as `text` with `backend` `"injected"`. An exception
  it raises MUST be returned as `model_call_error`, never raised:
  `urllib.error.HTTPError` with code 401 or 403 is `auth`, 429
  `rate_limit`, 408 or 504 `timeout`, any other code `network`;
  `socket.timeout`, `TimeoutError` or a `URLError` wrapping one is
  `timeout`; anything else `network`. The message is
  `<category> from injected backend`.
