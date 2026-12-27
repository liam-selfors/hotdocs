# Asset `schemas/manifest.schema.json`

Kind `data-schema` (`specs/architecture/asset-kind-data-schema.md`): the
JSON Schema of `.provenance.json`, stating exactly the shape
`interface/data/provenancemanifest.md` gives; that document stays the
source of truth. Its surface, the manifest's top-level keys (no `$defs`):

```
assets
attempt_history
attempts
code_files
depends_on
drivers
gate_versions
generated_at
generation
indirect_code
license_scan
model_pin
pipeline_version
prompt_version
provenance_hit
retry_feedback
secret_scan
spec_bundle_hash
spec_bundle_parts
testing_hash
verification_report
verification_run_id
```

The schema, place by place. Every object schema with listed keys has
`additionalProperties` `false` and `required` naming all its keys in the
order given; a nullable value's `type` is `["<type>", "null"]`; no
`$defs`, `enum`, `const`, `minLength`, `minItems`, `minimum` or `anyOf`
appears.

- `/`: `object` with keys, in the manifest's order, `spec_bundle_hash`,
  `spec_bundle_parts`, `model_pin`, `prompt_version`, `retry_feedback`,
  `generation`, `attempts`, `attempt_history`, `pipeline_version`,
  `gate_versions`, `provenance_hit`, `generated_at`,
  `verification_run_id`, `verification_report`, `license_scan`,
  `secret_scan`, `assets`, `drivers`, `code_files`, `depends_on`,
  `indirect_code`, `testing_hash`.
- Nullable strings: `spec_bundle_hash`, `model_pin`, `prompt_version`.
  `spec_bundle_parts`: nullable `object`, keys `spec`, `dependency_code`,
  both `string`. `retry_feedback`: nullable `array`, `items`
  `{"type": "string"}`. `verification_report`: nullable `object`;
  `license_scan`, `secret_scan`: `object`; these three have
  `additionalProperties` `true` and no `properties`.
- `generation`: `object`, keys `mode` (`string`), `generator_version`,
  `transcript_sha256` (nullable `string`), `turns`, `tool_calls`
  (nullable `integer`), `isolation` (nullable `string`).
- `attempts`: `integer`. `pipeline_version`: `string`. `provenance_hit`:
  `boolean`. `gate_versions` and `code_files`: `object`, no
  `properties`, `additionalProperties` `{"type": "string"}`.
  `depends_on`: `array`, `items` `{"type": "string"}`.
  `indirect_code`: nullable `object`, no `properties`,
  `additionalProperties` `{"type": "string"}`. `testing_hash`: nullable
  `string`.
- `generated_at`: `string`, `pattern`
  `^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$`.
  `verification_run_id`: `string`, `pattern` `-attempt-[0-9]+$`.
- `attempt_history`: `array`; `items` an `object` with keys `number`
  (`integer`), `outcome` (`string`), `retry_feedback` (`array` of
  `string`), `error_category` (nullable `string`), `failed_requirements`
  (`array` of `string`), `transcript_sha256` (nullable `string`).
- `assets`: `array`; `items` an `object` with keys `kind`, `path`
  (`string`), `definition_sha256` (nullable `string`), `adapter_sha256`
  (`string`), `versions` (`object`, no `properties`,
  `additionalProperties` `{"type": "string"}`), `lockfile_sha256`
  (nullable `string`).
- `drivers`: `array`; `items` an `object` with keys `name` (`string`),
  then `definition_sha256`, `adapter_sha256`, `versions`,
  `lockfile_sha256` as in `assets`.

"`array` of `string`" is `type` `array` with `items` `{"type": "string"}`.
Tests read the schema only through
`run = asset_runner("schemas/manifest.schema.json")`.
