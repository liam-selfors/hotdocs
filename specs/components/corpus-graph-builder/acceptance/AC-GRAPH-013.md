# AC-GRAPH-013

Covers: R-GRAPH-011
Kind: generated-test

```gherkin
Given a corpus with capability P-X, var VAR-Y, comp-a with
  depends_on [comp-b], realizes [P-X], uses_var [VAR-Y] and owners
  [pipeline-team], gen/a/.overrides.json holding ["x.py"],
  verification/a/.provenance.json holding {"model_pin": "m",
  "verification_report": {"overall": "pass"}}, and comp-b with no manifest
When build_corpus_graph and write_corpus_graph run, and
  run = asset_runner("schemas/graph.schema.json")
Then run("validate", [json.loads(<the written file's text>)]) is []
```
