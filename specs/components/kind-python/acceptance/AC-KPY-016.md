# AC-KPY-016

Covers: R-KPY-007
Kind: generated-test

The code directory `d = tmp_path / "out"` holds one file, `out.py`, shown
as Python string literals concatenated:

`"def report(line, verbose):\n"`
`"    print(line, flush=True)\n"`
`"    log(line, flush=False, quiet=True)\n"`
`"    return verbose is True\n"`

```gherkin
Given that code directory d
When strength_sites(d) is called
Then the list of "description" values is exactly
  ["out.py:4: verbose is True -> verbose is not True",
   "out.py:4: True -> False", "out.py:3: True -> False"]
```

No site comes from `flush=True` or `flush=False`; the `quiet=True`
keyword and the compared constant are still sites.
