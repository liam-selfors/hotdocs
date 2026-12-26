# AC-MUT-013

Covers: R-MUT-004
Kind: generated-test

A *marker* is a file outside `repo_root` whose path is written into the
test's source.

```gherkin
Given qux.py whose qux() returns 2 * 2, and two tests asserting
  qux.qux() == 4, the second first printing "SANDBOX-SAYS-HELLO" and
  also asserting (Path.cwd() / "specs").is_dir()
When score is called with both
Then faulty_tests is [the second], faulty_output maps it to text
  containing "SANDBOX-SAYS-HELLO", and mutation_error is None

Given one test asserting qux.qux() == 4 that, when the marker does not
  exist, creates it and sends its own process signal.SIGKILL
When score is called with it
Then mutation_error is None, faulty_tests is [] and mutation_score is
  1.0: the baseline ended from a signal, ran once more, and passed

Given one test that always prints "LOUD-FAILURE" and asserts False
When score is called with it
Then faulty_tests is [it], faulty_output maps it to text containing
  "LOUD-FAILURE", and mutation_score and mutation_error are None
