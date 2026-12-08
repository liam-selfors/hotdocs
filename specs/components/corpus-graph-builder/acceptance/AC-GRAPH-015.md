# AC-GRAPH-015

Covers: R-GRAPH-011
Kind: generated-test

G is AC-GRAPH-014's valid graph, {"nodes": {}, "edges": [], "aggregates":
{"orphan_capability_rate": 0, "orphan_component_rate": 0.5,
"orphan_var_rate": 1}}; "G with X" is G with X replacing that key. C is
the component node {"type": "component", "verification": None,
"provenance": None, "size_status": "unknown", "sealed": False,
"pinned_overrides": [], "owners": ["pipeline-team"], "documents":
{"component.md": "# A\n"}}.

```gherkin
Given run = asset_runner("schemas/graph.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  G with nodes {"P-X": {"type": "capability"}, "VAR-Y": {"type": "var"},
    "comp-a": C} -> []
  G with nodes {"P-X": {"type": "decision"}} -> ["/nodes/P-X: matches no
    option"]
  G with aggregates {} -> ["/aggregates: missing orphan_capability_rate",
    "/aggregates: missing orphan_component_rate", "/aggregates: missing
    orphan_var_rate"]
  G with each of the three rates None -> ["/aggregates/orphan_capability_rate:
    expected number", "/aggregates/orphan_component_rate: expected number",
    "/aggregates/orphan_var_rate: expected number"]
  G with each rate -0.5 -> the same three pointers, each "below 0"
  G with each rate 1.5 -> the same three pointers, each "above 1"
  G with aggregates holding also "extra": 0 -> ["/aggregates: unexpected
    extra"]
```
