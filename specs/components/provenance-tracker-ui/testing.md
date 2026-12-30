Uses: `specs/architecture/stand-in-shapes.md`

# Testing provenance-tracker-ui

**The faked provenance-tracker** is a module the test writes to
`<repo_root>/gen/provenance-tracker/provenance_tracker.py`, which
`R-UI-004` loads by path; nothing is monkeypatched. It defines
`check_readiness(repo_root, changed_ids=None, model=None, seed=0,
llm_backend=None)` and `last_requirement_failures(component_id,
repo_root)`, which returns `[]` unless a criterion says otherwise. A
criterion that looks at the arguments has it append them as a JSON line
to a file outside `repo_root`. `comp-ui-style` and `static/app.js` are
the real ones and need no fake.

**The report** is a plain `dict` with every `VerifyReport` field:
`scope` `"whole-corpus"`, or `"blast-radius"` when `changed_ids` is
given, `ready`, `components`, `capabilities` `{}`, `secret_scan` **S**,
`not_ready_reasons` `[]` and `notes` `[]`. Its entries have
`stand-in-shapes.md`'s shapes:

- a passing component is **A hit**; a failing one is a hit whose **V**
  has `overall` `"fail"`; a missing or not attempted one is **A miss**
  with `reason` `"no manifest"`, with or without an `AttemptRecord`
  file;
- a capability is `{"hit": True, "reason": None,
  "capability_scenario_report": {"<P-id>": {"overall": "pass",
  "scenarios": []}}, "environment_changes": []}`.

**`corpus-graph.json`** is `{"nodes": {...}, "edges": [{"from":
"comp-foo", "to": "comp-bar", "kind": "depends_on"}], "aggregates":
{}}`, `nodes` mapping each id to `{"type": "component"}` (or its own
type) and `edges` `[]` unless a criterion names some.

**An `AttemptRecord`** is written by the test itself, as JSON, to
`.hotdocs/attempts/<component_id>/<attempt_id>.json`, with every field
of its interface, `generation` `{}` and `verification` **V** with
`overall` `"fail"`.

**The result.** `render_tracker_ui` returns a plain `dict` with
`TrackerSnapshot`'s keys. A node element is the `<li class="node ...">`
of `R-UI-001`, found by its `data-node-id`; its visible text holds its
id. An `href` that starts with `#` is not external; any other `src` or
`href` is. `main` prints one line, `str(<out>/index.html)`: compare it
as a `Path`, both sides resolved. `comp-ui-style` gives `body` its
background colour, a light one, and a different, dark one in dark mode.
