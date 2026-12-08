# AC-GRAPH-014

Covers: R-GRAPH-011
Kind: generated-test

G is {"nodes": {}, "edges": [], "aggregates": {"orphan_capability_rate":
0, "orphan_component_rate": 0.5, "orphan_var_rate": 1}}; "G with X" is G
with X replacing (or adding) that key.

```gherkin
Given run = asset_runner("schemas/graph.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  G -> []
  G with edges [{"from": "comp-a", "to": "comp-b", "kind": "depends_on"},
    {"from": "comp-a", "to": "P-X", "kind": "realizes"},
    {"from": "comp-a", "to": "VAR-Y", "kind": "uses_var"}] -> []
  None -> ["/: expected object"]
  {} -> ["/: missing nodes", "/: missing edges", "/: missing aggregates"]
  {"nodes": None, "edges": None, "aggregates": None} -> ["/nodes: expected
    object", "/edges: expected array", "/aggregates: expected object"]
  G with "extra": 1 -> ["/: unexpected extra"]
  G with edges [None] -> ["/edges/0: expected object"]
  G with edges [{}] -> ["/edges/0: missing from", "/edges/0: missing to",
    "/edges/0: missing kind"]
  G with edges [{"from": None, "to": None, "kind": None}] ->
    ["/edges/0/from: expected string", "/edges/0/to: expected string",
    "/edges/0/kind: expected string"]
  G with edges [{"from": "a", "to": "b", "kind": "owns"}] ->
    ['/edges/0/kind: not allowed: "owns"']
  G with edges [{"from": "a", "to": "b", "kind": "realizes", "note": 1}]
    -> ["/edges/0: unexpected note"]
```
