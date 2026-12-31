# AC-GEN-019

Covers: R-GEN-018
Kind: generated-test

```gherkin
Given a cold-mode SpecBundle and a mock model that records what it
  was sent
When generate is called with that bundle
Then the mock model's recorded input instructs it that any dynamic
  dependency load must resolve from repo_root, never via a bare
  import, a sys.modules lookup, or a __file__-relative path, falling
  back to the tool root only when the directory is absent there, in the
  exact words R-GEN-018 gives

Given a repo_root with no gen/ directory, not even the fake python
  adapter, and a mock model whose reply holds widget_maker.py
When generate is called for comp-widget-maker
Then it returns a result with model_call_error and refused None and files
  holding widget_maker.py, which now stands under
  <repo_root>/gen/widget-maker/: its own dependencies and the python
  adapter came from the tool root
```
