# R-KCP-009

**R-KCP-009** — `apply_site(asset_file, site)` MUST read the file as
UTF-8 bytes decoded, split it with `str.splitlines(keepends=True)`,
check that piece `site["line"] - 1` exists and, stripped, equals
`site["option"]` (else raise `ValueError` and leave the file
unchanged), and write back, UTF-8 with no newline translation, every
other piece joined: exactly that line and its line ending removed,
every other character unchanged.
