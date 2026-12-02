# R-KDS-002

**R-KDS-002** — `layout_errors(asset_file)` MUST first read the file
as `specs/architecture/asset-kind-data-schema.md` "Layout" states and
return exactly one message, alone, when it cannot get a schema object:
`["parse error: not UTF-8"]` for bytes that are not UTF-8;
`["parse error: line <n>: <message>"]` when `json.loads` raises
`json.JSONDecodeError` `e`, `<n>` being `e.lineno` and `<message>`
`e.msg` (so an empty file gives
`["parse error: line 1: Expecting value"]`); and
`["schema must be an object"]` for JSON whose top value is not an
object. A schema object goes on to the walk `R-KDS-003` states.
