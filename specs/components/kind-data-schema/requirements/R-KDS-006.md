# R-KDS-006

**R-KDS-006** — `asset_runner(asset_file)` MUST return a callable
`run(entry: str, args: list)` that reads `asset_file` as it is at each
call. It checks, in this order: an `entry` other than `"validate"`
raises `AssetError("no entry <entry>")`; `args` not a list of one or
two items, or a second item that is not a `str`, raises
`AssetError("validate takes [instance] or [instance, definition]")`; a
file whose layout is invalid raises
`AssetError("invalid layout: <first layout_errors message>")`; a second
item `<name>` not a key of the root's `$defs` raises
`AssetError("no definition <name>")`. Otherwise it returns the error
list `R-KDS-007` states for `args[0]` checked against the root, or
against `$defs/<name>` when a name is given, at pointer `/`.
