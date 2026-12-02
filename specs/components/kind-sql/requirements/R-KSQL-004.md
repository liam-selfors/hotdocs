# R-KSQL-004

**R-KSQL-004** — `provision(repo_root)` MUST run `duckdb --version` as
`interface/library.md` "Running duckdb" states and return a
`ProvisionResult` (`interface/data/ProvisionResult.md`), never raising.
The version is the first whitespace-separated word of the stripped
stdout, without one leading `v`. The checks apply in this order, the
first that fails deciding:

- A timeout or a non-zero exit: `ok` false, `reason`
  `sql environment: duckdb --version failed`.
- `duckdb` not found, or a version whose `(major, minor, patch)` as
  integers is below `(2, 0, 0)`: `ok` false, `reason`
  `sql needs duckdb >= 2.0.0`.
- A version not matching `^\d+\.\d+\.\d+$`: `ok` false, `reason`
  `sql environment: duckdb --version printed <stripped stdout>`.
- Otherwise the lockfile step (`R-KSQL-005`), then `ok` true, `reason`
  `""`, `versions` `{"duckdb": "<x.y.z>"}`.

Every failure has `versions` `{}`. With no lockfile `provision` writes
nothing.
