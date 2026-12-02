# Kind sql — Non-Functional Constraints

- **Standard library only.** The module imports nothing outside
  Python's standard library, never `hotdocs` code and never the `duckdb`
  Python package: DuckDB is reached only as the `duckdb` program.
- **Network only to install.** The one process allowed the network is
  `provision`'s `INSTALL`; every other `duckdb` process runs with
  autoinstall and autoload off.
