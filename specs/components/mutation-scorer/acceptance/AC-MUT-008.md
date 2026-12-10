# AC-MUT-008

Covers: R-MUT-007
Kind: generated-test

```gherkin
Given qux.py defining qux() returning 4, and one test that asserts
  qux.qux() == 4 after starting, with subprocess.Popen and
  start_new_session=True, a Python child that starts a grandchild
  running time.sleep(600) with start_new_session=True, writes the
  grandchild's pid to a file named by the test, and exits at once
When score is called
Then it returns, and within 5 seconds no process with any pid written
  to that file is running
```
