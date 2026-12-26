# AC-MUT-017

Covers: R-MUT-002
Kind: generated-test

`ROOT` in the test is `Path(qux.__file__).resolve().parents[2]`, the
repo root as the code under test finds it. The scenarios call `score`
with `HOTDOCS_MUTATION_JOBS` set to `1`, and set
`mutation_scorer.os.getloadavg` (with pytest's `monkeypatch`) to return
`(0.0, 0.0, 0.0)`. `repo_root` is not a git work tree.

```gherkin
Given repo_root holding data/keep.txt with the text "x" and
  data/gone.txt with the text "g", qux.py defining a(x) returning x + 1
  and then spare(a, b) returning a + b, and one test that first asserts
  (ROOT / "data/keep.txt").read_text() == "x", (ROOT / "data/gone.txt")
  exists, and neither ROOT / "data/new.txt" nor ROOT / "data/made"
  exists; then writes "y" to data/keep.txt, deletes data/gone.txt,
  writes data/new.txt, creates data/made/f.txt, and writes 1 MiB to a
  file made with tempfile.mkstemp(); then asserts qux.a(1) == 2
When score is called with that test
Then mutation_error is None, survivors is exactly ["the one site of
  spare's a + b"], every other mutant is killed, and repo_root's own
  data/keep.txt still holds "x" and data/gone.txt still exists: before
  each run the copy was as it was at the start, and the 1 MiB file is
  far below the write cap

Given the same, with repo_root also holding 26000 empty files under
  data/many/
When score is called with that test
Then survivors is still exactly ["the one site of spare's a + b"]: what
  a run adds is counted beyond the copy's own files, so a copy of 26000
  files is not counted against the 50000-entry cap
