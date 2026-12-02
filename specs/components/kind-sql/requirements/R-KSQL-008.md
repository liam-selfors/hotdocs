# R-KSQL-008

**R-KSQL-008** — `strength_sites(asset_file)` MUST return one
`StrengthSite` per scan token below, in text order, counting only
non-comment tokens inside a view's or named query's query, never a
view's `CREATE OR REPLACE VIEW <name> AS`. "Before" and "after" mean
the neighbouring non-comment token of the same query. Words match
ignoring case, and a word's swap is lowercase when the token is
lowercase, else uppercase.

| Token | Swap |
| --- | --- |
| `=` `<>` `!=` `<` `>` `<=` `>=` | `<>` `=` `=` `>=` `<=` `>` `<` |
| name `AND` / `OR`, `TRUE` / `FALSE` | `OR` / `AND`, `FALSE` / `TRUE` |
| name `min` / `max` before `(` | `max` / `min` |
| name `NOT`, `DISTINCT` | `""` |
| name `NULL` after the name `IS` | `NOT NULL` |
| name `LEFT` before the name `JOIN` | `""` |
| name `JOIN` not after `LEFT`, `RIGHT`, `FULL`, `INNER`, `OUTER`, `CROSS`, `NATURAL`, `SEMI`, `ANTI`, `ASOF`, `POSITIONAL` | `LEFT JOIN` |
| number of digits only, the character before it not `.` | `str(int(token) + 1)` |
| `+` / `-` after a number, `)`, `]`, a quoted identifier or a name other than `SELECT`, `WHERE`, `AND`, `OR`, `NOT`, `ON`, `WHEN`, `THEN`, `ELSE`, `AS`, `BY`, `IN`, `IS`, `CASE`, `HAVING` | `-` / `+` |

A file with a structural error gives `[]`.
