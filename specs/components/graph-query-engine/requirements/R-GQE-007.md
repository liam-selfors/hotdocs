# R-GQE-007

**R-GQE-007** — MUST expose a `load_views(con, repo_root)` call that
  creates all eight views (`R-GQE-001`–`006`, `R-GQE-008`, `R-GQE-009`)
  on a given DuckDB connection from the asset `sql/views.sql` (`D405`).
  At each call it reads `Path(__file__).parent / "sql" / "views.sql"` as
  UTF-8, splits it with `split_sql` (`R-GQE-010`), replaces every
  `{repo_root}` in each statement's `sql` with `str(repo_root)` (an
  absolute path), and executes the statements in file order. The asset
  holds exactly those eight views, each its requirement's SQL, in the
  order the requirements number them (statements 1 to 8), so that each
  view reads only views before it; it follows
  `specs/architecture/asset-kind-sql.md`'s generator guidance.
  Idempotent: MUST NOT fail if called twice on the same connection
  (`CREATE OR REPLACE VIEW`). MUST raise, not swallow, any error a
  statement raises — a caller needs to know immediately if a view
  failed to create, not discover it later as a missing-table error.

  `read_yaml_frontmatter` MUST NOT be allowed to raise merely because a
  glob it reads matches zero files (unlike `read_text`, which tolerates
  this natively): a corpus legitimately has no `specs/vars/*.md`,
  `specs/product/*.md`, `specs/decisions/*.md` or
  `specs/components/*/component.md` files in some states (a project
  `hotdocs init` set up without `--example` has no component at all)
  (`D13`). After substituting `{repo_root}`, `load_views` MUST replace
  each call `read_yaml_frontmatter('<glob>', filename:=true)` whose
  glob matches no file (DuckDB's `glob`) with
  `(SELECT NULL::VARCHAR AS id, NULL::VARCHAR AS title, NULL::VARCHAR AS status, NULL::VARCHAR AS filename WHERE false)`.
  Every view then still exists and returns zero rows. That relation,
  the glob checks and `R-GQE-005`'s empty view are the only SQL the
  Python holds.
