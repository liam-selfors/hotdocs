# R-VISION-007

**R-VISION-007** — An HTTP failure MUST be returned as `model_call_error`
  and never raised, classified as `R-VISION-002` classifies an
  exception, with message `<category> from <provider>` (`HTTP <code>`
  appended after a space for an `HTTPError`); a reply that is not the
  shape `R-VISION-004` or `R-VISION-005` reads is `network` with message
  `unexpected reply from <provider>`. `complete_with_images` makes at
  most one request and writes no file.
