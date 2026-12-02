# AC-KSQL-012

Covers: R-KSQL-009
Kind: generated-test

```gherkin
Given tmp_path / "a.sql" written with write_bytes as
  b"-- name: q\r\nSELECT x FROM t WHERE NOT x.a < 1;\r\n"
And sites = strength_sites(that path), whose descriptions are exactly
  ["2: NOT -> (removed)", "2: < -> >=", "2: 1 -> 2"]
When apply_site(that path, sites[0]) is called
Then the file's bytes are exactly
  b"-- name: q\r\nSELECT x FROM t WHERE  x.a < 1;\r\n"
And after the file is restored, apply_site(that path, sites[1]) makes
  its bytes exactly b"-- name: q\r\nSELECT x FROM t WHERE NOT x.a >= 1;\r\n"
And apply_site with dict(sites[2], token="7") raises ValueError and
  leaves the file unchanged
```
