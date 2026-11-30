# R-VISION-001

**R-VISION-001** — Before resolving anything, `complete_with_images` MUST
  check `images` and, on the first failure, return `text` `null`,
  `backend` `null` and `model_call_error` category `invalid_request`
  with exactly this message, calling no provider: `no images` for an
  empty list; `at most 8 images, got <n>` for more than `MAX_IMAGES`;
  then, for each path in order, `no such image: <path>` when it is not a
  file, `not a PNG: <path>` when its bytes do not start with
  `b"\x89PNG\r\n\x1a\n"`, and
  `image too large: <path> (<n> bytes, at most 5000000)` when it has
  more than `MAX_IMAGE_BYTES` bytes, `<path>` written as `str(path)`.
