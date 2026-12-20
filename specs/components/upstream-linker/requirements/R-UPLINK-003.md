# R-UPLINK-003

**R-UPLINK-003** — `environment_python(repo_root)` MUST return the
  interpreter of the project's python environment
  (`specs/architecture/upstream-projects.md`, "Declaring an upstream"):
  when `<repo_root>/environments/python/requirements.lock` is a file,
  `str(repo_root / ".hotdocs" / "env" / "python" / "bin" / "python")`
  (`... / "Scripts" / "python.exe"` on Windows), never resolved, and it
  raises `UpstreamError("python environment not built: run hotdocs upstream sync")`
  when that path is not an executable file (`os.access(..., os.X_OK)`);
  with no lock, `sys.executable`. It builds nothing.
