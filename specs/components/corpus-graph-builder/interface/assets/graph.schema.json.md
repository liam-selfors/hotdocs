# Asset `schemas/graph.schema.json`

Kind `data-schema` (`specs/architecture/asset-kind-data-schema.md`): the
JSON Schema of `verification/corpus-graph.json`, stating exactly the
shape `interface/data/CorpusGraph.md` gives; that document stays the
source of truth. Its surface:

```
$defs/component_node
$defs/other_node
aggregates
edges
nodes
```

The schema, place by place. Every object schema here has
`additionalProperties` `false` unless stated, lists `required` in the
order given, and uses no keyword but those named (no `minItems`,
`minLength` or `pattern` anywhere):

- `/`: `type` `object`; required `nodes`, `edges`, `aggregates`.
- `nodes`: `type` `object`, no `properties`, its `additionalProperties`
  the schema `{"anyOf": [{"$ref": "#/$defs/component_node"},
  {"$ref": "#/$defs/other_node"}]}`.
- `edges`: `type` `array`; `items` an object with required `from`, `to`,
  `kind`: `from` and `to` `type` `string`, `kind` `type` `string` with
  `enum` `["depends_on", "realizes", "uses_var"]`.
- `aggregates`: `type` `object`; required `orphan_capability_rate`,
  `orphan_component_rate`, `orphan_var_rate`, each `type` `number` with
  `minimum` `0` and `maximum` `1`, written as the JSON integers `0` and `1`.
- `$defs/component_node`: `type` `object`; required `type`,
  `verification`, `provenance`, `size_status`, `sealed`,
  `pinned_overrides`, `owners`, `documents`: `type` is `type` `string`
  with `const` `"component"`; `verification` and `provenance` `type`
  `["object", "null"]` with `additionalProperties` `true` and no
  `properties`; `size_status` `type` `string` with `enum` `["ok", "over",
  "unknown"]`; `sealed` `type` `boolean`; `pinned_overrides` `type`
  `array` with no `items`; `owners` `type` `array` with `items`
  `{"type": "string"}`; `documents` `type` `object` with
  `additionalProperties` `{"type": "string"}`.
- `$defs/other_node`: `type` `object`; required `type`: `type` `string`
  with `enum` `["capability", "var"]`.

Tests read the schema only through `run = asset_runner("schemas/graph.schema.json")`.
