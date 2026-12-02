# R-LINT-038

**R-LINT-038** — Every SQL query a rule runs MUST be a named query of
  the asset `sql/rules.sql` (`D405`), run by name: the linter reads
  `Path(__file__).parent / "sql" / "rules.sql"` as UTF-8 once per `lint`
  call, splits it with `graph-query-engine`'s `split_sql`, and executes
  the `sql` of the statement with that `name` on the corpus's `graph`
  connection, using its rows in the order returned. The asset holds
  exactly the seven named queries `R-LINT-020`, `R-LINT-021` and
  `R-LINT-031` give, in that order, each as written there, and follows
  `specs/architecture/asset-kind-sql.md`'s generator guidance; the
  Python holds no SQL of its own and no model call.
