# AC-ASSEMBLE-033

Covers: R-ASSEMBLE-021
Kind: generated-test

The corpus is `testing.md`'s, written with `write_fixture`: `foo`
(`depends_on="[]"`), `bar` (`depends_on="[comp-foo]"`), `baz`
(`depends_on="[comp-bar]"`) and `qux` (`depends_on="[comp-baz]"`), each
with `legacy/<slug>/<slug>.py` holding `X = 1\n`.

```gherkin
Given that corpus
When b = assemble("comp-qux", repo_root) is called
Then sorted(b.indirect_code) == ["bar", "foo"], and each value starts
  "sha256:" followed by 64 lowercase hex digits

Given legacy/foo/foo.py changed to "X = 2\n"
When b2 = assemble("comp-qux", repo_root) is called
Then b2.indirect_code["foo"] differs from b.indirect_code["foo"],
  b2.indirect_code["bar"] equals b.indirect_code["bar"], and
  b2.spec_bundle_hash and b2.spec_bundle_parts equal b's

Given legacy/foo/.provenance.json written with "{}"
When assemble("comp-qux", repo_root) is called again
Then its indirect_code equals b2.indirect_code

When assemble("comp-baz", repo_root) is called
Then its indirect_code has exactly the key "foo"

When assemble("comp-bar", repo_root) is called
Then its indirect_code == {}
```
