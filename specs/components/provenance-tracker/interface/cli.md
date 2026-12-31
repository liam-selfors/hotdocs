# CLI

```
hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] [--seed=<n>] \
  [--rerun=<P-id>...] [--rerun-on-env-drift] [--repo-root=<dir>] [--format=json|text]
hotdocs track feedback <component-id> [--repo-root=<dir>]
```

`main(argv)` receives `argv` beginning `["verify", ...]` or `["track",
"feedback", ...]`; every flag takes its value as `--flag=value` or as the
next argument, and `--changed` and `--rerun` may repeat. A next argument
that starts with `--` is never a flag's value: that flag has none, a
usage error (`D442`). `main` calls `check_readiness`
and `last_requirement_failures` through this module's own global names,
so a test may replace them, with a `check_readiness` that returns a dict
or an object.

`hotdocs verify` (`R-TRACK-009`/`010`, `D88`/`D93`) answers "will a merge
pass": without `--changed` it checks the whole corpus, with it that blast
radius. Intersecting capabilities are checked-then-run against `capability-scenario-verifier`
(`D89`/`D92`). `--model` is needed only for a capability that needs a fresh run;
without it, that capability is reported not ready (`R-TRACK-010`).
`--rerun` names a capability whose scenarios are run and recorded again
even when its record is current; it needs `--model` (`R-TRACK-020`).
`--rerun-on-env-drift` takes no value: a component or capability whose
only miss is its environment is run again where `verify` runs, with no
model, and nothing is recorded (`R-TRACK-018`, `R-TRACK-019`); it is for CI, whose interpreter and tools are
rarely the generating machine's. `--format=text` (default) prints `ready` or `not ready`, then each
`not_ready_reasons` entry on its own line, then `note: <text>` for each
`notes` entry; `--format=json` prints the
result as JSON, converted as `R-TRACK-007` converts its inputs.

`track feedback` (`R-TRACK-008`, `D3`) prints the named component's most
recent failing `R-id`s, comma-separated, ready for `hotdocs generate
<component-id> --retry-feedback=...` (`D86`/`D93`), or nothing if no
failed attempt exists.

There is no `hotdocs track write`: `component-gate-runner` calls
`write_attempt_record` directly.

**Exit codes (`hotdocs verify`):**

| Code | Meaning |
| --- | --- |
| `0` | Ready — every item in scope has current, passing provenance. |
| `1` | Not ready — see `not_ready_reasons`. |
| `2` | Usage error: an unknown argument, a non-integer `--seed`, an invalid `--format`, a flag given no value, a value given to `--rerun-on-env-drift`, a blank `--model` or one starting with `-`, or a `--rerun` `R-TRACK-020` rejects. |

**Exit codes (`hotdocs track feedback`):**

| Code | Meaning |
| --- | --- |
| `0` | Ran (output may be empty if no failed attempt exists). |
| `2` | Usage error: no `<component-id>`, an unknown argument, or a first word other than `verify` or `track feedback`. |

Every usage error prints `usage error: <cause>`, then the usage line, to
stderr before exiting `2`, never a traceback.
