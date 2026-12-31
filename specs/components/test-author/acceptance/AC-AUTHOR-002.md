# AC-AUTHOR-002

Covers: R-AUTHOR-002
Kind: generated-test

```gherkin
Given a repo_root whose gen/widget-maker/widget_maker.py and
  gen/widget-maker/.provenance.json each hold the text
  "TARGET-CODE-MARK", a bundle for comp-widget-maker that holds it
  nowhere, a test-probe stand-in returning ok False with one error
  finding, and a mock model that records each prompt and replies with a
  valid marked test file
When author_test(bundle, "mock", repo_root=<tmp>, llm_backend=<mock>)
  is called
Then three prompts were recorded, the first and two repairs, and
  "TARGET-CODE-MARK" is in none of them
```
