# AC-KSQL-011

Covers: R-KSQL-008
Kind: generated-test

```gherkin
Given testing.md's m.sql
When strength_sites is called on it
Then the list of each site's "description" is exactly
  ["2: DISTINCT -> (removed)", "2: - -> +", "2: 2 -> 3", "2: + -> -",
   "2: 1 -> 2", "4: min -> max", "4: MAX -> MIN", "5: JOIN -> LEFT JOIN",
   "5: != -> =", "5: LEFT -> (removed)", "5: NULL -> NOT NULL",
   "6: NOT -> (removed)", "6: <= -> >", "6: 3 -> 4", "6: OR -> AND",
   "6: = -> <>", "6: true -> false", "6: AND -> OR", "6: < -> >=",
   "6: 0 -> 1", "6: AND -> OR", "6: not -> (removed)"]
And the second site is exactly {"description": "2: - -> +",
  "offset": 48, "token": "-", "swap": "+"}, and every site has exactly
  the keys description, offset, token, swap with
  text[offset:offset + len(token)] == token
And a file holding "SELECT 1;\n" (a structural error) gives []
```

No site comes from line 1's `OR`, strings, the quoted identifier,
comments, `->>`, `:=`, `1.5`, `::`, `t1`, `c1`, `inner join`, the `-`
after `,` or `AND`, or `null` after `not`.
