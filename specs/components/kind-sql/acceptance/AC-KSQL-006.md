# AC-KSQL-006

Covers: R-KSQL-005
Kind: generated-test

```gherkin
Given the logging fake duckdb (testing.md) and repo_root = tmp_path /
  "proj" with environments/sql/extensions.txt holding exactly
  "spatial\n\nh3 FROM community\n"
When provision(repo_root) is called
Then the result is exactly {"ok": True, "reason": "",
  "versions": {"duckdb": "2.0.1"}, "lockfile_sha256": "sha256:" +
  hashlib.sha256(<the file's bytes>).hexdigest(), "interpreter": None},
  repo_root / ".hotdocs/env/sql/extensions" is a directory, and log.txt
  is exactly these lines, <ext> being
  str(repo_root.resolve() / ".hotdocs/env/sql/extensions"):
  "ARGS :memory:", "SET extension_directories=['<ext>'];",
  "INSTALL spatial;", "ARGS :memory:",
  "SET extension_directories=['<ext>'];", "INSTALL h3 FROM community;"
And after the lockfile is rewritten as
  "spatial\nnosuch FROM community\njson\n" and log.txt deleted,
  provision gives ok False, versions {}, lockfile_sha256 the new
  file's hash and reason exactly "sql environment: install nosuch FROM
  community failed: IO Error: Failed to download extension nosuch",
  and log.txt holds no line "INSTALL json;"
And with the lockfile "Spatial!\n", reason is exactly
  "sql environment: install Spatial! failed: not an extension"
```
