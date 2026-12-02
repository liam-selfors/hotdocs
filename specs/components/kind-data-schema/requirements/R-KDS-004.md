# R-KDS-004

**R-KDS-004** — `surface(asset_file)` MUST return `{"names": names}`:
the sorted list, by Python's string order, of the keys of the root's
`properties` and of `"$defs/<name>"` for each key of the root's
`$defs`, either absent giving none. A file whose layout is invalid
gives `{"names": []}`; `surface` never raises.
