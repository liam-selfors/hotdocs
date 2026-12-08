# R-KDS-009

**R-KDS-009** — `apply_site(asset_file, site)` MUST find the site of
`strength_sites(asset_file)` whose `description` equals
`site["description"]` (none, or a file whose layout is invalid, raises
`ValueError` and leaves the file unchanged), make that one edit to the
parsed schema as `specs/architecture/asset-kind-data-schema.md`
"Strength check" tables it, every other key keeping its value and
order, and write the file as UTF-8 text
`json.dumps(schema, indent=2) + "\n"`.
