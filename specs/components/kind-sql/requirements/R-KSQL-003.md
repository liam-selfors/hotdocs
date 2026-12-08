# R-KSQL-003

**R-KSQL-003** — `surface(asset_file)` MUST return `{"names": names}`,
`names` the sorted list of the names of the file's views and named
queries (`interface/library.md` "Statements"). A file with any
structural error, a file that is not UTF-8 included, gives
`{"names": []}`. `surface` starts no process and never raises.
