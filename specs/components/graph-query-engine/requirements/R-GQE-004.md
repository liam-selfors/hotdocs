# R-GQE-004

**R-GQE-004** — The `component_context` view, statement 4 of
  `sql/views.sql`, MUST return one row per component, just its `Purpose` section's text (`D21`):

```sql
CREATE OR REPLACE VIEW component_context AS
SELECT
  id AS component_id,
  regexp_extract(body, '##\s*Purpose\s*\n(.*?)(?:\n##|$)', 1, 's') AS purpose
FROM component_docs;
```

  The `'s'` (DOTALL) flag MUST be present — without it, `.` does not
  match newlines, so a multi-line `Purpose` section silently extracts
  to an empty string instead of erroring. Depends on
  `R-GQE-003`'s `component_docs` view, not raw files directly.
  The section ends at the next `##` heading or, when `Purpose` is the
  last section, at the end of the body (`D446`).
