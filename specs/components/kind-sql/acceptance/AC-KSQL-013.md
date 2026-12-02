# AC-KSQL-013

Covers: R-KSQL-008
Kind: generated-test

The calibration pair, on testing.md's `c.sql`. `T` is
`{"tasks": [{"id": "t1", "owner": "ann", "status": "open", "priority": 2}, {"id": "t2", "owner": "ann", "status": "open", "priority": 3}, {"id": "t3", "owner": "bob", "status": "done", "priority": 5}, {"id": "t4", "owner": "bob", "status": "open", "priority": 1}], "owners": [{"name": "ann"}, {"name": "bob"}, {"name": "cy"}]}`.
A suite is a list of `(name, args, expected)`. Strong:
`("open_tasks", [{}, T], [{"id": "t1", "owner": "ann"}, {"id": "t2", "owner": "ann"}])`,
`("owner_load", [{}, T], [{"n": 0, "name": "bob"}, {"n": 0, "name": "cy"}, {"n": 2, "name": "ann"}])`,
`("busy", [{}, T], [{"name": "ann"}])`. Weak: its first two entries.

```gherkin
Given those fixtures
When strength_sites is called on c.sql
Then the descriptions are exactly ["3: <> -> =", "3: AND -> OR",
  "3: >= -> <", "3: 2 -> 3", "7: LEFT -> (removed)", "7: = -> <>",
  "11: > -> <=", "11: 1 -> 2"]
And each suite passes on c.sql unmutated through asset_runner
And, for each site in turn, on a fresh copy of c.sql with apply_site
  applied, a site is killed when some call raises AssetError or
  returns a value != expected
Then the strong suite kills 8 of 8 (100%, at or above the 80% bar)
  and the weak suite kills exactly 6 of 8 (75%, below it): the
  survivors are "11: > -> <=" and "11: 1 -> 2"
```
