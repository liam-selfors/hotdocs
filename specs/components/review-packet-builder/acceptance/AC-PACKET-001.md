# AC-PACKET-001

Covers: R-PACKET-001
Kind: generated-test

```gherkin
Given a repo whose main holds specs/components/foo/component.md, and a
  branch "work" checked out from it with one commit adding the line
  "A changed purpose." to that file
When build_review_packet runs
Then spec_diff contains the line "+A changed purpose." and names
  specs/components/foo/component.md, and does not contain a line that
  file already had on main with a leading "+"
```
