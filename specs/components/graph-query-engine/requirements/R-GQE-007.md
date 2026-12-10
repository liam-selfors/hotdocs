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

  No view needs DuckDB's `yaml` extension (`D414`). After substituting
  `{repo_root}`, `load_views` MUST replace each call
  `read_yaml_frontmatter('<glob>', filename:=true)` with the relation
  `interface/library.md` defines for that glob: its files' frontmatter
  parsed with PyYAML, or, when the glob matches no file (DuckDB's
  `glob`), `(SELECT NULL::VARCHAR AS id, NULL::VARCHAR AS title, NULL::VARCHAR AS status, NULL::VARCHAR AS filename WHERE false)`,
  so every view exists even in an empty corpus (`D13`). It MUST NOT
  install or load any extension. Those relations and `R-GQE-005`'s
  empty view are the only SQL the Python holds.
