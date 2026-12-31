# AC-AUTHOR-003

Covers: R-AUTHOR-003
Kind: generated-test

```gherkin
Given a repo_root whose gen/widget-maker/.provenance.json is
  {"model": "model-a"} beside a widget_maker.py, a test-probe stand-in
  returning ok False with one error finding, and a mock model that
  records the model argument of each call and replies with a valid marked
  test file
When author_test(bundle for comp-widget-maker, "model-b",
  repo_root=<tmp>, llm_backend=<mock>) is called
Then the mock was called three times, each time with model "model-b",
  and the result's model is "model-b"
```
