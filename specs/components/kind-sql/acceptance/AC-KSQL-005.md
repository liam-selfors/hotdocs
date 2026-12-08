# AC-KSQL-005

Covers: R-KSQL-004
Kind: generated-test

```gherkin
Given DuckDB 2.0.0 or later on PATH and tmp_path as repo_root
When provision(tmp_path) is called
Then the result has exactly the keys "ok", "reason", "versions",
  "lockfile_sha256", "interpreter", with ok True, reason "",
  lockfile_sha256 None, interpreter None, and versions a dict whose
  only key is "duckdb" and whose value matches ^\d+\.\d+\.\d+$ with an
  integer major part of 2 or more, and tmp_path is still empty
And with PATH set to an empty directory (testing.md) the result is
  exactly {"ok": False, "reason": "sql needs duckdb >= 2.0.0",
  "versions": {}, "lockfile_sha256": None, "interpreter": None}
And with the logging fake duckdb (testing.md) whose version line is
  "v1.4.2 (Andium) 1d7a3b5e" the result is exactly that same dict
And with version line "hello", reason is exactly
  "sql environment: duckdb --version printed hello" and versions {}
And with the failing fake, reason is exactly
  "sql environment: duckdb --version failed" and versions {}
And with the default version line, the result is exactly {"ok": True,
  "reason": "", "versions": {"duckdb": "2.0.1"},
  "lockfile_sha256": None, "interpreter": None}
```
