# Library

The importable module is `run_environment`
(`gen/run-environment/run_environment.py`).

```
prepare(component_id: str, repo_root: Path) -> RunEnvironment
prepare_capability(capability_id: str, repo_root: Path) -> RunEnvironment
containment() -> Containment
unsafe_signals(paths: list[Path]) -> list[str]
signalling_lines(path: Path) -> set[int]
kill_tree(pid: int) -> None
end_marked(token: str, run_pid: int) -> None
```

`kill_tree` and `end_marked` are `specs/architecture/run-environment.md`'s
"Timeouts" and "Ending a run": `kill_tree` SIGKILLs every process
descended from `pid`, found from `/bin/ps -A -o pid=,ppid=` when it is
called, then `pid` itself; `end_marked` SIGKILLs every process of the
current user whose `HOTDOCS_RUNS`, split on `:`, holds `token`, except
`run_pid` and the calling process. Neither raises: a process that is gone
or cannot be signalled is skipped, and when `ps` or `/proc` cannot be
read, nothing is killed. Every component that starts runs uses these two
rather than its own (`D459`).

`containment`, `unsafe_signals` and `signalling_lines` are
`specs/architecture/run-environment.md`'s "Containing a run" and "When a
run is not contained" (`D459`); they need no `prepare` and never raise.
`unsafe_signals` reads each path that is a `.py` file and returns its
findings, file by file in the order given, then by line; a file that
cannot be read or parsed gives none. `signalling_lines` returns every
line number, from the `def` line to the function's last line, of each
function in the file that sends signals, nested functions and methods
included; `set()` for a file that cannot be parsed.

`prepare` reads `<repo_root>/specs/components/<slug>/component.md`
frontmatter: its `assets` line as `specs/architecture/asset-kinds.md`
reads it and its `drivers` line as `specs/architecture/test-drivers.md`
reads it. `prepare_capability` reads the `drivers` line of the
`specs/product/*.md` whose frontmatter `id` is `capability_id`; it
declares no assets.

Adapters are found by each document's Lookup, the tool root being the
parent of the nearest directory named `gen` above this module's own
file, and loaded by path afresh on every call, with
`sys.dont_write_bytecode` true while it loads so no `__pycache__` is
written beside it.

Implements: `specs/architecture/asset-kinds.md`, `specs/architecture/test-drivers.md`, `specs/architecture/run-environment.md`
