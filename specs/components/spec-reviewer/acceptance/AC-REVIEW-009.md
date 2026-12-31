# AC-REVIEW-009

Covers: R-REVIEW-003
Kind: generated-test

```gherkin
Given testing.md's baz corpus, whose AC-BAZ-001 names, in its last step,
  one word of comp-foo's interface, one of the glossary, one of its own
  interface, one of its requirement followed by "<x>", and the word
  nowhere_word, which stands nowhere else, and in its first step the word
  given_word, which stands nowhere else either
When check(["comp-baz"], repo_root) runs with no model
Then AC-BAZ-001's invisible_reference findings have exactly one token,
  "nowhere_word"
```
