# R-GQE-010

**R-GQE-010** — `split_sql(text)` MUST return one dict
  `{"form", "name", "sql"}` per statement of `text`, in order, reading
  it as `specs/architecture/asset-kind-sql.md` "Layout" does (`D405`):
  left to right, `'...'` is a string (`''` inside it is a quote),
  `"..."` a quoted identifier, `--` a comment to the end of the line and
  `/* ... */` a comment; outside them each `;` ends a statement, whose
  `sql` is the text from the end of the previous statement (or the start
  of `text`) up to and including that `;`, unchanged.

  After its leading whitespace and comments, a statement that begins
  `CREATE OR REPLACE VIEW <name>` (the keywords in any case, separated
  by whitespace) has `form` `"view"`. A statement whose leading comments
  include a line that is exactly `-- name: <name>` and whose text after
  them begins with `SELECT` or `WITH` (any case) has `form` `"query"`.
  `<name>` matches `[a-z_][a-z0-9_]*`. Text after the last `;` that is
  only whitespace and comments is ignored.

  It MUST raise `ValueError`, its message containing `line <n>`, for:
  an unclosed string, quoted identifier or comment (`<n>` the line of
  its opening character); a statement of neither form; and other text
  after the last `;` (for these two, `<n>` the line of the first
  character that is not whitespace or inside a comment). Lines count
  from 1.
