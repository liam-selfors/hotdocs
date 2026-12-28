# AC-RUNENV-013

Covers: R-RUNENV-012
Kind: generated-test

`os.kill` and `os.killpg` are replaced by recorders that signal nothing
for the whole scenario.

```gherkin
Given those recorders
When kill_tree(0), kill_tree(1) and kill_tree(-1) are called
Then neither recorder was called
```
