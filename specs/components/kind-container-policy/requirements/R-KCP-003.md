# R-KCP-003

**R-KCP-003** — `surface(asset_file)` MUST return `{"names": names}`,
`names` the sorted list of the option names (the first column of
`interface/library.md`'s "Reading the policy" table, `--ulimit=nofile`
included as written) that the policy's options set. A file whose
`layout_errors` is not empty, one that is not UTF-8 included, gives
`{"names": []}`; `surface` never raises and starts no process.
