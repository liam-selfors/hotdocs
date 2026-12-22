# AC-UPLINK-004

Covers: R-UPLINK-003
Kind: generated-test

```gherkin
Given a repo_root with no environments/ directory
When environment_python(repo_root) is called
Then it returns sys.executable

Given environments/python/requirements.lock existing and no .hotdocs/
When environment_python(repo_root) is called
Then it raises UpstreamError with exactly
  "python environment not built: run hotdocs upstream sync", and no
  .hotdocs/ directory was created

Given that lock and .hotdocs/env/python/bin/python existing as an empty
  file with mode 0o644
When environment_python(repo_root) is called
Then it raises the same UpstreamError

Given that file's mode changed to 0o755
When environment_python(repo_root) is called
Then it returns str(repo_root / ".hotdocs" / "env" / "python" / "bin" / "python")
```

Skip on Windows.
