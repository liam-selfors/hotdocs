# R-KSQL-007

**R-KSQL-007** — `run` MUST read each `tables` entry `<table>: <value>`,
in order, before starting `duckdb`:

- a `dict` gives its `"columns"` (column to DuckDB type text, in order)
  and its `"rows"`;
- a list gives its rows: an empty list raises
  `AssetError("no rows for <table>; give columns")`; a row whose set of
  keys differs from the first row's raises
  `AssetError("rows of <table> differ in keys")`; the columns are the
  first row's keys in order, each typed from its non-null values,
  checked in this order: `bool` `BOOLEAN`, `int` `BIGINT`, `float`
  `DOUBLE`, `str` `VARCHAR`, `list` or `dict` `JSON`, all null
  `VARCHAR`. Values of two of these types raise
  `AssetError("mixed types in <table>.<column>")`, an `int` beside a
  `float` included.

Each table is created and filled as "The run script" step 5 states, so
a value comes back as DuckDB renders it: a `DATE` as `"2024-02-29"`, a
`DECIMAL` as `"2.50"`, a `JSON` value as the list or object it holds.
