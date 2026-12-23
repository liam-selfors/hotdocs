# AC-RUNENV-008

Covers: R-RUNENV-008
Kind: generated-test

```gherkin
Given specs/components/foo/acceptance/fixtures/helper.py holding
  "VALUE = 2\n", and a test file asserting that
  hotdocs_fixtures.helper.VALUE == 2 after
  "from hotdocs_fixtures import helper"
When env = prepare("comp-foo", repo_root) is called
Then env.ok is true and, read at once,
  sorted(p.name for p in (Path(env.plugin_dir) / "hotdocs_fixtures").iterdir())
  is ["__init__.py", "helper.py"]
And when that test then runs as testing.md says, it passes

Given also fixtures/broken.py holding "raise RuntimeError('boom')\n"
When prepare("comp-foo", repo_root) is called
Then ok is false and failure_message is exactly
  "fixture specs/components/foo/acceptance/fixtures/broken.py failed to import: RuntimeError: boom"

Given instead fixtures/2nd.py holding "X = 1\n" beside helper.py
When prepare("comp-foo", repo_root) is called
Then ok is false and failure_message is exactly
  "fixture specs/components/foo/acceptance/fixtures/2nd.py: name is not an identifier"

Given no fixtures directory
When prepare("comp-foo", repo_root) is called
Then ok is true and plugin_dir holds only hotdocs_run_plugins.py
```
