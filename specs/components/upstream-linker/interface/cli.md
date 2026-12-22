# CLI

```
hotdocs upstream sync [--repo-root=<dir>]
```

`main(argv)` receives `argv` beginning `["upstream", "sync", ...]`.
`--repo-root` defaults to the current directory and takes its value as
`--repo-root=<dir>` or as the next argument.

It calls `sync` and prints, to stdout, `wrote <path>` for each written
shim, then `removed <path>` for each removed directory, then exactly
one last line, `upstream shims: <n> current`, `<n>` the number of
distinct qualified ids in the project's `depends_on` lines.

**Exit codes:**

| Code | Meaning |
| --- | --- |
| `0` | Every shim is now current. |
| `2` | Usage error: a first word other than `upstream`, a second other than `sync`, an unknown argument, or `--repo-root` given last with no value. |
| `3` | Configuration error: `sync` raised `UpstreamError`. `main` prints one line to stderr, `upstream sync: <message>`, and nothing to stdout. |
