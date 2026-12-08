# `ProvisionResult`

```json
{"ok": true, "reason": "", "versions": {"duckdb": "2.0.1"}, "lockfile_sha256": null, "interpreter": null}
```

A plain `dict` with exactly these five keys.

- `ok`: `true` exactly when `duckdb --version` printed a version of
  2.0.0 or later and every lockfile extension installed.
- `reason`: `""` when `ok`; otherwise one of the messages `R-KSQL-004`
  and `R-KSQL-005` state.
- `versions`: `{"duckdb": "<x.y.z>"}` when `ok`, the version as printed
  without its leading `v`; `{}` otherwise.
- `lockfile_sha256`: `"sha256:"` followed by the lowercase hex SHA-256
  of the raw bytes of `<repo_root>/environments/sql/extensions.txt`
  when that file exists, whatever `ok` is; `null` (`None`) otherwise.
- `interpreter`: always `null` (`None`); only the `python` kind has one.
