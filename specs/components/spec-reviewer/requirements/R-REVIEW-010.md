# R-REVIEW-010

**R-REVIEW-010** — When a criterion's `complete` call returns a
  `model_call_error`, `check` MUST add one finding, `criterion_id` that
  criterion, `kind` `model_call_error`, `token` `""` and `message`
  `the model could not be called (<category>): <message>`, with the
  error's own `category` and `message`, leave that criterion's
  `writable` entry `null`, and make no `complete` call for any later
  criterion, one that comes after it in `criteria_checked`, which is
  sorted by id: each later criterion keeps its deterministic checks, gets a
  `writable` entry `null`, and adds no model finding. `main` returns `1`
  when any finding is `model_call_error`, since the model never checked
  the criteria (`D416`).
