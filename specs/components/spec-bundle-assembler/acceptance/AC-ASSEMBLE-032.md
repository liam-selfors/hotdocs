# AC-ASSEMBLE-032

Covers: R-ASSEMBLE-020
Kind: generated-test

A fixture's text holds the marker FIXTURE_MARK_7 so its absence can be
checked.

```gherkin
Given the library's basic corpus (`testing.md`), with
  specs/components/foo/acceptance/fixtures/pdf.py holding
  "# FIXTURE_MARK_7\ndef minimal_pdf():\n    return b'%PDF'\n" and
  fixtures/a_net.py holding "PORT = 0\n", and a criterion AC-FOO-001
When cb = assemble_criterion("comp-foo", "AC-FOO-001", repo_root) is called
Then cb.fixtures == {"a_net": "PORT = 0\n", "pdf": <pdf.py's text>},
  and cb.testing ends with "\n## Fixture: hotdocs_fixtures.a_net\n\n
  Import it; never copy it.\n\nPORT = 0\n" followed by the same
  section for pdf, without the line break inside the quoted text

When b = assemble("comp-foo", repo_root) is called
Then no string value of b, and no value in its dict fields, contains
  "FIXTURE_MARK_7" or "hotdocs_fixtures"
And b.spec_bundle_hash differs from the hash of the same corpus
  without fixtures/pdf.py, and b.spec_bundle_parts["dependency_code"]
  does not

Given the same corpus without the fixtures directory
When assemble_criterion is called the same way
Then cb.fixtures == {} and cb.testing contains no "## Fixture:"
```
