# AC-MUT-009

Covers: R-MUT-009
Kind: generated-test

`ROOT` in `qux.py` is `Path(__file__).resolve().parents[2]`, the repo
root as the code finds it from its own location. Every scenario calls
`score` with `HOTDOCS_MUTATION_JOBS` set to `1`.

```gherkin
Given repo_root not in a git work tree, holding data/keep.txt with the
  text "x", and qux.py defining DRY = True, then tidy(), which sets
  p = ROOT / "data" / "keep.txt", calls p.unlink() when not DRY and
  returns p.read_text(), then spare(a, b) returning a + b, and one test asserting qux.tidy() == "x"
When score("comp-qux", repo_root, [that test], environment) is called
Then repo_root/data/keep.txt still holds "x", mutation_error is None,
  and survivors is exactly [the one site of spare's a + b], every other
  mutant being killed: the mutant flipping DRY deleted the file in its
  copy only, and the copy was restored before spare's mutant ran, which
  passes only if the file is back

Given repo_root a git work tree (git init, every file committed) with
  .gitignore holding "big/" and an ignored file big/blob.txt, the same
  qux.py and data/keep.txt, and one test asserting qux.tidy() == "x"
  and not (ROOT / "big").exists()
When score is called with that test
Then mutation_error is None, faulty_tests is [], and
  repo_root/data/keep.txt and repo_root/big/blob.txt are unchanged
