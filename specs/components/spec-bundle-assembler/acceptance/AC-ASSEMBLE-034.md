# AC-ASSEMBLE-034

Covers: R-ASSEMBLE-022
Kind: generated-test

The corpus is `testing.md`'s basic one (`foo`), plus
`specs/architecture/shared.md` holding frontmatter `id: arch-shared`,
`title: Shared`, `status: draft`, `owners: [team-a]`, `depends_on: []`,
then `# Shared`, a blank line and `One.`, and
`specs/components/foo/testing.md` whose first line is
"Uses: `specs/architecture/shared.md`", then a blank line and
"Build x with an int.".

```gherkin
Given that corpus
When b = assemble("comp-foo", repo_root) is called
Then b.testing_hash starts "sha256:" followed by 64 lowercase hex
  digits

Given the line "One." of specs/architecture/shared.md changed to "Two."
When b2 = assemble("comp-foo", repo_root) is called
Then b2.testing_hash differs from b.testing_hash, and
  b2.spec_bundle_hash and b2.spec_bundle_parts equal b's

Given that changed corpus
When h = criterion_headers("comp-foo", repo_root) is called
Then h has exactly the key "AC-FOO-001", and h["AC-FOO-001"] is
  "# hotdocs-criterion: sha256:" followed by the lowercase hex SHA-256
  of json.dumps({"criterion_text": cb.criterion_text,
  "requirement_text": cb.requirement_text, "interface": cb.interface,
  "glossary": cb.glossary, "testing": cb.testing}, sort_keys=True,
  ensure_ascii=False, separators=(",", ":")) encoded as UTF-8, where
  cb = assemble_criterion("comp-foo", "AC-FOO-001", repo_root)

Given the corpus without specs/components/foo/testing.md
When assemble("comp-foo", repo_root) is called
Then its testing_hash is "sha256:" plus the hex SHA-256 of b""
```
