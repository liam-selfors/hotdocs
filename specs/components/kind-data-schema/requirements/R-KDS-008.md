# R-KDS-008

**R-KDS-008** — `strength_sites(asset_file)` MUST return one
`StrengthSite` (`interface/data/StrengthSite.md`) per site
`specs/architecture/asset-kind-data-schema.md` "Strength check" states,
in its order: the root's own sites in the table's order, then each
subschema's sites and its subschemas', depth first, in the place's key
order, the root's `$defs` values last. A `type` of `"null"` alone gives
no site. A file whose layout is invalid gives `[]`.
