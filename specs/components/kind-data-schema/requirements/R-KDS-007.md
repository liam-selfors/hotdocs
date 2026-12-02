# R-KDS-007

**R-KDS-007** — `run("validate", ...)` MUST return the list of strings
`<instance pointer>: <message>`, `[]` for a valid instance, with the
messages, type rules and check order
`specs/architecture/asset-kind-data-schema.md` "Running criteria"
states. At each place: `type` first (`expected <types joined with " or ">`,
ending that place's checks); then `enum`, `const`, `minimum`,
`maximum`, `minLength`, `pattern`, `anyOf`, `minimum` and `maximum`
applying only to numbers and `minLength` and `pattern` only to strings;
then for an object each `required` name missing,
then each key in the instance's order (a property's schema, else an
`additionalProperties` schema, else `unexpected <key>` when it is
`false`, else nothing); for a list `minItems`, then each item at
`<pointer>/<index>`. A place holding `$ref` is checked as the
definition it names, at the same pointer.
