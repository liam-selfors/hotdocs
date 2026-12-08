# AC-AGENT-004

Covers: R-AGENT-004
Kind: generated-test

```gherkin
Given a generator stand-in, the real engine, a file
  <tmp>/outside/secret.txt holding "s3cret", a file
  <tmp>/repo/canary.txt, and a loop stand-in whose script is:
  write_file "work/widget.py" with
  "import os\nKEY = os.environ.get('ANTHROPIC_API_KEY')\n"; write_file
  "scratch/test_w.py" with one test asserting widget.KEY is None,
  os.listdir("/sys/class/net") == ["lo"], os.path.exists(p) is False
  for p each of the absolute paths of secret.txt and canary.txt, and
  that open("/probe-write", "w") raises OSError; check_import;
  run_scratch_tests; finish
When generate_agentic(bundle for comp-widget, "m",
  repo_root=<tmp>/repo) is called with ANTHROPIC_API_KEY set to "k" in
  the test's environment
Then check_import's result starts "0\n", run_scratch_tests' result
  starts "0\n" and contains "1 passed", and the result's isolation is
  "podman" or "docker"

Given CONTAINER_ENGINES set to ("/nonexistent/engine",) and a script
  that writes "work/widget.py" with "A = 1", calls check_import, then
  finish
When generate_agentic is called
Then check_import's result is the error
  "no container engine available: code is not run" and isolation is
  "none"; and with allow_unisolated_exec=True check_import starts "0\n"
  and isolation is "unisolated"

Given repo_root/gen/kind-python/kind_python.py, a stand-in adapter whose
  provision(repo_root) returns ok true, versions {}, lockfile_sha256
  None and interpreter a shell script outside repo_root that appends one
  line to a log file beside it and then runs the test's own
  sys.executable with its arguments, and CONTAINER_ENGINES set to
  ("/nonexistent/engine",)
When generate_agentic is called with a script of write_file
  "work/widget.py" with "A = 1", check_import, run_scratch_tests,
  finish, that repo_root and allow_unisolated_exec=True
Then check_import's result starts "0\n", and the log holds exactly two
  lines, one for check_import and one for run_scratch_tests
```
