# AC-IMPACT-017

Covers: R-IMPACT-013
Kind: generated-test

```gherkin
Given testing.md's git fixture with comp-app (depends_on
  ["up:comp-foo"]), comp-two (depends_on ["up:comp-foo", comp-app]),
  comp-other (no depends_on), the upstream-linker stand-in, and nothing
  changed
When compute_blast_radius(["up:comp-foo"], repo) runs
Then precondition_error is None and impacted is exactly
  [{"component_id": "comp-app", "reason": "transitive-interface",
    "via": "up:comp-foo", "guarantee_ids": None},
   {"component_id": "comp-two", "reason": "transitive-interface",
    "via": "up:comp-foo", "guarantee_ids": None}]

When compute_blast_radius(["up:comp-zzz"], repo) runs
Then impacted is [] and precondition_error is None

When compute_blast_radius(["comp-app", "up:comp-foo"], repo) runs
Then impacted is exactly comp-app with reason "direct" and via None,
  then comp-two with reason "transitive-interface" and via "up:comp-foo"

When compute_blast_radius(["comp-other"], repo) runs
Then impacted is exactly comp-other with reason "direct": no entry
  names up:comp-foo
```
