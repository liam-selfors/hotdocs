# AC-GEN-015

Covers: R-GEN-014
Kind: generated-test

```gherkin
Given two repo_root directories, each with a stand-in
  gen/cache-manager/cache_manager.py (testing.md) whose get returns a hit
  with files {"widget_maker.py": "A = 1\n"} in the first and
  {"widget_maker.py": "B = 2\n"} in the second, and a mock model counting
  its calls
When generate is called in the same process with the first repo_root and
  then with the second
Then neither call raises, the results' files are {"widget_maker.py":
  "A = 1\n"} and {"widget_maker.py": "B = 2\n"}, both with cache_hit
  true, and the mock model was never called
```
