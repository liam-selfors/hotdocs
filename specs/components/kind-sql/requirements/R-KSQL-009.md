# R-KSQL-009

**R-KSQL-009** — `apply_site(asset_file, site)` MUST read the file as
UTF-8 bytes decoded, check that `text[offset:offset + len(token)]`
equals `site["token"]` (else raise `ValueError` and leave the file
unchanged), and write back, UTF-8 with no newline translation,
`text[:offset] + swap + text[offset + len(token):]`: exactly one token
replaced or removed, every other character, newlines included,
unchanged.
