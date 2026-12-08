# AC-GRAPH-016

Covers: R-GRAPH-011
Kind: generated-test

C is AC-GRAPH-015's component node {"type": "component", "verification":
None, "provenance": None, "size_status": "unknown", "sealed": False,
"pinned_overrides": [], "owners": ["pipeline-team"], "documents":
{"component.md": "# A\n"}}; "C with X" replaces that key of C.

```gherkin
Given run = asset_runner("schemas/graph.schema.json")
When run("validate", [instance, "component_node"]) is called for each
  instance below
Then it returns exactly the list given:
  C -> []
  None -> ["/: expected object"]
  {} -> ["/: missing type", "/: missing verification", "/: missing
    provenance", "/: missing size_status", "/: missing sealed", "/: missing
    pinned_overrides", "/: missing owners", "/: missing documents"]
  C with every value None -> ["/type: expected string", "/size_status:
    expected string", "/sealed: expected boolean", "/pinned_overrides:
    expected array", "/owners: expected array", "/documents: expected
    object"]
  C with type "capability" -> ['/type: not allowed: "capability"']
  C with size_status "huge" -> ['/size_status: not allowed: "huge"']
  C with owners [None] -> ["/owners/0: expected string"]
  C with documents {"component.md": None} -> ["/documents/component.md:
    expected string"]
  C with also "extra": 1 -> ["/: unexpected extra"]

When run("validate", [instance, "other_node"]) is called instead
Then: {"type": "var"} -> []; None -> ["/: expected object"]; {} ->
  ["/: missing type"]; {"type": None} -> ["/type: expected string"];
  {"type": "decision"} -> ['/type: not allowed: "decision"'];
  {"type": "var", "x": 1} -> ["/: unexpected x"]
```
