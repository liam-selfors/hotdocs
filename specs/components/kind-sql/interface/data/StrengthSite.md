# `StrengthSite`

```json
{"description": "2: < -> >=", "offset": 42, "token": "<", "swap": ">="}
```

A plain `dict` with exactly these four keys; the example is a site of
the file `-- name: q\r\nSELECT x FROM t WHERE NOT x.a < 1;\r\n`.

- `description`: `<line>: <token> -> <swap>`, with the token's line as
  the scan counts it, and `(removed)` in place of an empty `swap`.
- `offset`: the token's character offset in the file's decoded text.
- `token`: the token as written.
- `swap`: the text that replaces it in the mutant, `""` for a removal.
