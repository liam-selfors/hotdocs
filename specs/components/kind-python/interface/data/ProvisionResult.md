# `ProvisionResult`

```json
{"ok": true, "reason": "",
 "versions": {"python": "3.14", "packages": {"pluggy": "1.6.0", "pytest": "9.2.0"}},
 "lockfile_sha256": null, "interpreter": "/usr/local/bin/python3"}
```

A plain `dict` with exactly these five keys.

- `ok`: `true` exactly when the environment is ready.
- `reason`: `""` when `ok`; otherwise one of the messages `R-KPY-004` and `R-KPY-005`
  state.
- `versions`: when `ok`, the decoded output of the environment
  program (`R-KPY-004`): `"python"` the project's pin when it has one, else the
  interpreter's full version, and `"packages"` an object mapping each
  reachable package's normalized name to its installed version, sorted
  by name (`D410`); `{}` otherwise.
- `lockfile_sha256`: `"sha256:"` plus the lowercase hex SHA-256 of the
  lock's bytes whenever the lock exists, `ok` or not; `null` without one.
- `interpreter`: the absolute path, as a `str`, of the Python that runs
  the component's tests when `ok`; `null` otherwise.
