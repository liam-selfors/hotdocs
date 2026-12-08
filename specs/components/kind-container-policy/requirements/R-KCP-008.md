# R-KCP-008

**R-KCP-008** — `strength_sites(asset_file)` MUST return one
`StrengthSite` (`interface/data/StrengthSite.md`) per option of the
policy, in file order: `{"description": "<n>: <option> removed",
"line": <n>, "option": <option>}`, `<n>` the option's line number as
`interface/library.md` "Reading the policy" counts it (skipped lines
counted) and `<option>` the stripped line. Skipped lines are never
sites. A file whose `layout_errors` is not empty gives `[]`.
