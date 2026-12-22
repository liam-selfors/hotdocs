# CLI

```
hotdocs init [<dir>] [--example] [--reconfigure] [--provider <name>]
    [--model <name>] [--base-url <url>] [--api-key-env <NAME>]
    [--auth <login|key>] [--no-test] [--yes]
hotdocs init [<dir>] --check [--model <name>]
```

`main(argv)` and `run(argv, ...)` receive everything after the `init` word. Every flag takes its
value as `--flag=value` or as the next argument; `--example`,
`--reconfigure`, `--no-test`, `--yes` and `--check` take none. `--check`
(`R-INIT-010`) checks an initialised project and changes nothing, testing
`--model`'s model when given, else the configured one. `<dir>` defaults to the
current directory.

**Exit codes:**

| Code | Meaning |
| --- | --- |
| `0` | Finished, with every prerequisite present (with `--check`, and the connection ok). |
| `1` | Refused before writing anything (a name collision, or `<dir>` is the tool's own repository), or `--reconfigure` or `--check` on a directory that is not an initialised project, or on a failed save. |
| `2` | Usage error. |
| `3` | Finished, but a prerequisite is missing (with `--check`, or the connection failed). |
