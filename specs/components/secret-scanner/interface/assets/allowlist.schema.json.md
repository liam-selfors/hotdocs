# Asset `schemas/allowlist.schema.json`

Kind `data-schema` (`specs/architecture/asset-kind-data-schema.md`): the
JSON Schema of `.secret-allowlist.json`, stating exactly the shape
`interface/data/Allowlist.md` gives; that document and `R-SECRET-012`
stay the source of truth. Its surface (no `$defs`):

```
entries
version
```

The schema, place by place; each object has `additionalProperties`
`false` and `required` naming all its keys in the order given, and no
keyword but those named appears:

- `/`: `type` `object`, keys `version`, `entries`.
- `version`: `type` `integer`, `const` `1`.
- `entries`: `type` `array`; `items` a `type` `object` with keys `file`,
  `type`, `hashed_secret`, `reason`:
  - `file`: `type` `string`, `pattern` F =
    `^(?!/)(?!(.*/)?\.\.(/|$))[A-Za-z0-9_./-]+$` (only those characters,
    no leading `/`, no `..` segment);
  - `type`: `type` `string`;
  - `hashed_secret`: `type` `string`, `pattern` `^sha1:[0-9a-f]{40}$`;
  - `reason`: `type` `string`, `enum` `["planted-fixture",
    "public-constant"]`.

The pairing of `reason` with `file` or `type`, and the seal, are not in
the schema. Tests read the schema only through
`run = asset_runner("schemas/allowlist.schema.json")`, and build a hash
as `"sha1:" + "0" * 40`, never a random-looking literal.
