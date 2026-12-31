Uses: `specs/architecture/stand-in-shapes.md`

# Testing review-packet-builder

Unless a criterion says otherwise, every criterion builds `repo_root`
as a git repository with at least one commit and a `provenance-tracker`
stand-in at `<repo_root>/gen/provenance-tracker/provenance_tracker.py`
in place of the real one (the real one calls `impact-analyzer`, which
rejects a spec id the corpus does not hold). The stand-in defines
`check_readiness(repo_root, changed_ids=None, model=None, seed=0,
llm_backend=None)` returning a `VerifyReport`-shaped dict written as a
Python literal (`True`, `False`, `None`, never JSON spelling, never
`repr` of an already-`repr`'d value) and
`last_requirement_failures(component_id, repo_root)` returning `[]`.
Each criterion states what that dict reports; a spec id such as
`R-FOO-002` exists only in the fixture's files and that dict.

**The packet** is a plain `dict` with the interface's keys, read as
`packet["spec_diff"]`. There is no public rendering function: a test of
the markdown reads what `main` prints.

**The report.** The stand-in's dict is a `VerifyReport`, its values the
ones `stand-in-shapes.md` gives:

```python
{
    "scope": "blast-radius", "ready": True,
    "components": {"comp-foo": <A hit, its V and L for comp-foo>},
    "capabilities": {},
    "secret_scan": <S>,
    "not_ready_reasons": [], "notes": [],
}
```

That is the plain report: a criterion that says nothing about it uses
exactly this one, with `changed_ids` `["comp-foo"]`, and a criterion
that names a difference changes only that. The packet's fields come from
it as follows, whatever `changed_ids` holds:

- `regenerated_components`: the keys of `components`, in order, and also
  the keys of `verification_results`, `provenance_hit_status` (each
  one's `hit`) and `screenshots`.
- `verification_results`: each component's `verification_report`, as
  read, so `None` for a miss, which is `stand-in-shapes.md`'s **A
  miss** with `reason` `"code differs"`: its report and scans are
  `None`, and it adds no flag and no residual risk.
- `compliance_flags.license_scan`: the components whose `license_scan`
  has `blocked` true; a flagged scan is **L** with `evaluated` true, `reason`
  `None`, `blocked` true and `matches` `[{"reference_id": "ref-123", "license_family":
  "gpl-3.0", "risk_tier": "high", "score": 0.9}]`.
- `compliance_flags.secret_scan`: the top-level `secret_scan` with
  `component_id` `None` when its `flagged` is true, else `[]`; a flagged
  one is `{"flagged": True, "matches": [{"rule_id": "AWS Access Key", "risk_tier": "high",
  "file": "a/b.py", "line": 3}]}` and **S**'s other fields.
- `capability_scenarios`: every key of `capabilities`, whose values look
  like `{"capability_scenario_report": {"P-ZERO-EDIT": {"overall":
  "pass", "scenarios": []}}, "hit": True, "reason": None,
  "environment_changes": []}`. The tracker has already picked the ones
  that intersect, so no capability file is needed.
- `residual_risk`: one entry per component whose report has `overall`
  `"pass"` and a `mutation_score` below 1.0, with the message
  `mutation_score 0.9 < 1.0 despite overall=pass` for a score of 0.9.

Only an exception from `check_readiness` makes `main` return 1. No spec
file has to exist for an id the report or `changed_ids` names.

**The repository.** Create it with `git init -b main` and no remote, so
`main` is the default branch. Changes that belong to the PR are commits
on a branch `work` checked out from `main`; `spec_diff` is then the diff
from `main` to `HEAD` over `specs/` alone, every file under it that the
branch changed and nothing under `gen/`. Commits made on `main`
itself make the diff base the empty tree. `sealed: true` is a line of
`component.md`'s frontmatter, between its two `---` lines. A pinned override is a
`gen/<slug>/.overrides.json` holding `{}`, committed on `work` and absent
on `main`. Set
`user.name` and `user.email` with `git -c`, never in the user's own
configuration.

**The markdown.** A section starts at its `## ` or `### ` heading and ends
before the next line that starts with `## ` or `### `; an entry is a line
that starts with `- `; blank lines in it don't count. The
headings a test may look for are `## Exemption Changes`,
`### License Scan`, `### Secret Scan`, `## Verification Results`,
`## Capability Scenarios`, `## Provenance Hit Status` and
`## Screenshots`. For any other field, check that its text is in the output, not
under which heading, and never compare a placeholder's wording: check
that its section holds a line and no entry line. `## Screenshots` is the
exception: `R-PACKET-014` gives its two fixed lines word for word.
`## Verification Results` holds no `### ` heading.
`## Exemption Changes` always holds a line starting `**Sealed:**` and one
starting `**Pinned Overrides:**`, each followed by its component ids or
by no id (`R-PACKET-012`).
