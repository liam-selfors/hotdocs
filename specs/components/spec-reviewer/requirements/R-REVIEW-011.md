# R-REVIEW-011

**R-REVIEW-011** — `check` MUST keep the model's verdict on each
  criterion and reuse it while what was asked is unchanged (`D426`). A
  criterion's **key** is `"sha256:"` plus the SHA-256 hex digest of the
  UTF-8 bytes of the model identifier, a newline, and the exact prompt
  `R-REVIEW-004` builds for it. Before that criterion's `complete` call,
  `check` reads `<repo_root>/.hotdocs/spec-check/<criterion_id>.json`;
  when it is a JSON object whose `key` equals the key, it makes no call
  and uses the file's `writable` and `gaps` as if the model had replied
  with them, and adds the criterion's id to `cached`. Otherwise, after a
  reply that parses (`R-REVIEW-004`), it writes that file, replacing any
  earlier one, as `{"key", "prompt_sha256", "model", "checked_at",
  "writable", "gaps"}`, `prompt_sha256` the SHA-256 hex digest of the
  prompt's UTF-8 bytes alone,
  `checked_at` the UTC time as `YYYY-MM-DDTHH:MM:SSZ` and `gaps` the
  gaps it added for that criterion without `criterion_id`. A reply that
  does not parse and a `model_call_error` write nothing. With `fresh`
  true, no file is read, and each parsed reply is still written.
