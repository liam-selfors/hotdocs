# `CriterionBundle`

```json
{
  "component_id": "comp-foo",
  "criterion_id": "AC-FOO-003",
  "covers": "R-FOO-003",
  "criterion_text": "<Given/When/Then prose>",
  "requirement_text": "<the covered R-id's own text from requirements/>",
  "interface": "<interface/ content>",
  "glossary": "<specs/glossary.md body>",
  "dependency_interfaces": { "comp-bar": "<bar/interface/ content>" },
  "testing": "<testing.md, its Uses: documents and asset-kind test author guidance (R-ASSEMBLE-016), or \"\">",
  "fixtures": { "pdf": "<acceptance/fixtures/pdf.py text>" }
}
```

A dataclass with these fields in this order, `dependency_interfaces`
defaulting to `{}`, `testing` to `""` and `fixtures` to `{}`
(`R-ASSEMBLE-020`), that also reads as a mapping (`bundle["covers"]`,
`bundle.get("covers")`), as `SpecBundle` does.

