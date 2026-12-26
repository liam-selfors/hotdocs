# AC-RUNENV-012

Covers: R-RUNENV-012
Kind: generated-test

Every process a scenario starts is a Python child running
`time.sleep(120)`; the test kills any still running at teardown.

```gherkin
Given a child A started with subprocess.Popen, which starts a grandchild
  B with start_new_session=True and writes B's pid to a file, and an
  unrelated child C
When kill_tree(A.pid) is called
Then within 5 seconds A and B are no longer running and C is

Given a child D whose HOTDOCS_RUNS is "1111:2222", a child E whose
  HOTDOCS_RUNS is "3333", and a child F with no HOTDOCS_RUNS, each
  started with start_new_session=True
When end_marked("2222", 0) is called
Then within 5 seconds D is no longer running and E and F are

Given a child G whose HOTDOCS_RUNS is "4444"
When end_marked("4444", G.pid) is called
Then G is still running

Given PATH set to an empty directory, and no process listing possible
  because sys.platform is set to "plan9"
When kill_tree(999999) and end_marked("x", 0) are called
Then neither raises
