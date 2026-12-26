# `Containment`

```json
{"contained": true, "note": "contained by sandbox-exec", "tool": "sandbox-exec"}
```

A dataclass with these fields, plus:

- `prefix(writable: Path | None = None) -> list[str]`: the command
  prefix of `specs/architecture/run-environment.md`'s "Containing a
  run", `[]` when `tool` is null. With `writable` and `tool`
  `sandbox-exec`, the profile is the mutation runs' one, `<sandbox>`
  being `writable`'s real path; with any other `tool`, `writable` is
  ignored.
- `to_dict()`: the JSON above.

`tool` is `"sandbox-exec"`, `"unshare"`, `"bwrap"` or null; it is null
both when the caller contains the run (`contained` true, `note`
`contained by the caller`) and when nothing does (`contained` false).
