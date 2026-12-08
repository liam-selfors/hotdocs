# R-CORPUS-002

**R-CORPUS-002** — `Corpus.graph` MUST be a new DuckDB connection on
  which `graph-query-engine`'s `load_views(connection, repo_root)` has
  been called, never `None`. No DuckDB extension is installed or
  loaded on it (`D405`): `load_corpus` makes no network call.
