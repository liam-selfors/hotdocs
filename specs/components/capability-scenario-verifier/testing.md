# Testing capability-scenario-verifier

Every synthetic `repo_root` in which a test is run plants the `python`
adapter `gen/kind-python/kind_python.py`, so no criterion depends on the
tool's own:

```python
import sys


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {}, "lockfile_sha256": None,
            "interpreter": sys.executable}
```

**The planted wrapper interpreter** is an executable file
`<repo_root>/pywrap` (mode `0o755`, POSIX shell) with exactly the lines

    #!/bin/sh
    HOTDOCS_WRAPPED=1 exec '<sys.executable>' "$@"

the test's own `sys.executable` written in, and the planted adapter's
`provision` returns `"interpreter": str(Path(repo_root) / "pywrap")`
(with `from pathlib import Path`). A `provision` that reports `ok`
`False` returns
`{"ok": False, "reason": "python environment: no lock", "versions": {},
"lockfile_sha256": None, "interpreter": None}`.

**The environment.** Preparing a capability always provisions the
`python` kind through that planted adapter, though a capability declares
no assets: the `versions` its `provision(repo_root)` returns are, as
returned, `versions["python"]` of the record's `environment`, and `ok`
`False` makes every scenario that would run a test `fail`. The lock's hash
in `environment` is of `<repo_root>/environments/python/requirements.lock`
itself, never the adapter's `lockfile_sha256`. Neither that lock nor
anything in the planted adapter's directory is part of `content_hash`;
every file under a realizing component's `gen/<slug>/` is.

**A current record.** A test gets one by calling
`run_capability_gates(capability_id, repo_root, "m")` with the fake
`test-author`: `"m"` is a model id, and with nothing changed since, the
next check is a hit. It then rewrites only the fields it varies in
`verification/capabilities/<P-id>/.provenance.json`.

**A current committed test** is
`verification/capabilities/<P-id>/generated-test/test_<scenario id
lowercased, - as _>.py` whose first line is `# hotdocs-criterion:
sha256:` plus the lowercase hex SHA-256 of the UTF-8 of
`json.dumps({k: bundle[k] for k in ("criterion_text", "requirement_text",
"interface", "glossary", "testing")}, sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`, `bundle` being what the fake `author_test`
received. The model and the seed are not part of it.
