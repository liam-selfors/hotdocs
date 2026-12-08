# R-KSQL-001

**R-KSQL-001** — The module MUST define `KIND = "sql"`,
`GATE_VERSION = "kind-sql@1.0.0"`, `TIMEOUT_SECONDS = 30` and
`class AssetError(Exception)`, the one exception type `asset_runner`'s
callable raises for a failure of the asset or of DuckDB. It MUST make no
model call, start no process but `duckdb`, and import nothing from
`hotdocs`, from any other component or from the `duckdb` Python
package.
