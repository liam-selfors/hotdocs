# `ProvisionResult`

```json
{"ok": true, "reason": "", "versions": {"podman": "6.2.1"}, "lockfile_sha256": null, "interpreter": null}
```

A plain `dict` with exactly these five keys.

- `ok`: `true` exactly when an engine was found, its `info` exited 0,
  and the probe image is present or was pulled.
- `reason`: `""` when `ok`; otherwise one of the messages `R-KCP-004`
  states.
- `versions`: `{<engine>: <version>}` (`interface/library.md`, "Finding
  the engine") whenever an engine was found, `ok` or not; `{}` with
  none.
- `lockfile_sha256`: always `null` (`None`); the kind has no lockfile.
- `interpreter`: always `null` (`None`); only the `python` kind names
  one.
