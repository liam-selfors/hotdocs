# AC-PROV-028

Covers: R-PROV-024
Kind: generated-test

M, G and A are testing.md's.

```gherkin
Given run = asset_runner("schemas/manifest.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  M with generation: {} -> ["/generation: missing mode", "/generation:
    missing generator_version", "/generation: missing transcript_sha256",
    "/generation: missing turns", "/generation: missing tool_calls",
    "/generation: missing isolation"]
  M with generation: G with every value None -> ["/generation/mode:
    expected string"]
  M with generation: G plus "x": 1 -> ["/generation: unexpected x"]
  M with attempt_history: [None] -> ["/attempt_history/0: expected object"]
  M with attempt_history: [{}] -> ["/attempt_history/0: missing <k>" for
    each of A's six keys, in A's order]
  M with attempt_history: [A with every value None] ->
    ["/attempt_history/0/number: expected integer",
    "/attempt_history/0/outcome: expected string",
    "/attempt_history/0/retry_feedback: expected array",
    "/attempt_history/0/failed_requirements: expected array"]
  M with attempt_history: [A plus "x": 1] -> ["/attempt_history/0:
    unexpected x"]
  M with attempt_history: [A with retry_feedback [None] and
    failed_requirements [None]] -> ["/attempt_history/0/retry_feedback/0:
    expected string", "/attempt_history/0/failed_requirements/0: expected
    string"]
```
