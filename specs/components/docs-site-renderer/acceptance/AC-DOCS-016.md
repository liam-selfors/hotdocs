# AC-DOCS-016

Covers: R-DOCS-002
Kind: llm-judge
Screenshots: AC-DOCS-014

```gherkin
Given the detail pages AC-DOCS-014 left open, comp-alpha's (size "ok")
  and comp-beta's (size "over"), each in the light and the dark scheme
When a person looks at them
Then each page's size status is shown as text with a coloured bar
  beside it, comp-beta's bar is clearly a warning colour that differs
  from comp-alpha's, the text is easy to read against its background in
  both schemes, and nothing on the page overlaps or is cut off
```
