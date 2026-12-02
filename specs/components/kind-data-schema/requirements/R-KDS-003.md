# R-KDS-003

**R-KDS-003** — For a schema object, `layout_errors` MUST return the
walk's messages in walk order, `[]` when there are none, as
`specs/architecture/asset-kind-data-schema.md` "Layout" states. Each
place's keys are checked in file order: an annotation key gives
nothing whatever its value; a key not in the subset, or `$defs`,
`$schema` or `$id` below the root, gives
`unsupported keyword <key> at <pointer>`; a key whose value is not of
its form gives `bad <key> at <pointer>`, at most one per key, and its
subschemas are not walked; a `$ref` of the right form whose name is not
a key of the root's `$defs` gives `unresolved <ref> at <pointer>`.
A key of the right form has its subschemas walked at once, depth first,
before the place's next key: each `properties` value, an
`additionalProperties` object, `items`, each `anyOf` option, each
`$defs` value. After the walk, each definition, in `$defs` order, from
which following only `$ref`s and `anyOf` options leads back to itself
gives `ref cycle at /$defs/<name>`. `<pointer>` is the place holding the key, `/` for the
root, its keys escaped (`~0`, `~1`).
