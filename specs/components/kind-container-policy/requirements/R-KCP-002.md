# R-KCP-002

**R-KCP-002** — `layout_errors(asset_file)` MUST return
`["parse error: not UTF-8"]` alone when the file's bytes are not valid
UTF-8; otherwise one message per line that is neither skipped nor
valid, in line order, as `interface/library.md` "Reading the policy"
states: `line <n>: option not allowed: <stripped line>` for a line that
fully matches no pattern of its table, and `line <n>: duplicate <option
name>` for a valid line whose option name an earlier valid line set.
An empty list means the layout is valid. A policy with no options is
valid. `layout_errors` starts no process.
