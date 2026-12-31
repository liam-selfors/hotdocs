# R-TRACK-023

**R-TRACK-023** — For a non-sealed component whose `check_provenance`
  hits, `check_readiness` MUST compare the committed manifest's
  (`gen/<slug>/.provenance.json`) `testing_hash` with its `ProvenanceKey`'s before `R-TRACK-022`
  (`D465`):

  - a string that differs: the component is not ready, with the one
    `not_ready_reasons` entry
    `<id>: testing.md or a file on its Uses: line changed since the record — hotdocs generate <id> re-authors its stale tests`;
  - absent or `null`, when `specs/components/<slug>/testing.md` exists:
    it calls `spec-bundle-assembler`'s `criterion_headers(component_id,
    repo_root)` once. The criteria checked are exactly that dict's keys. A criterion is
    stale when its committed test
    `verification/<slug>/generated-test/test_<id>.py` (`<id>` lowercased,
    `-` as `_`) is missing or its first line, without its line ending,
    differs from the header given. With any stale, the component is not
    ready, with the one entry
    `<id>: tests stale (<ids>) — hotdocs generate <id> re-authors them`,
    `<ids>` the stale ids sorted and joined by `, `. With none stale it
    stays as the hit makes it;
  - equal, or absent or `null` without a `testing.md`: nothing changes.

  `spec-bundle-assembler` is loaded lazily (`D98`). A component this
  rule makes not ready is not run again under
  `R-TRACK-022`, which changes nothing when the manifest's
  `indirect_code` equals the key's (both `{}` included). Nothing is
  recorded. When at least one component was
  checked by its headers and found with none stale, `notes` ends with
  `<m> records predate testing hashes; hotdocs generate --reverify-only --all-stale refreshes them without a model, and verify is faster after that`,
  `<m>` that count, after `R-TRACK-022`'s line.
