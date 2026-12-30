# AC-PACKET-010

Covers: R-PACKET-010
Kind: generated-test

```gherkin
Given main holding gen/foo/foo.py and specs/components/foo/component.md,
  and a branch "work" whose one commit rewrites gen/foo/foo.py to 50
  lines "MARKER_<n> = <n>" and adds one line to component.md
When build_review_packet runs
Then spec_diff names specs/components/foo/component.md, and the text
  "MARKER_" is nowhere in json.dumps(packet)
```
