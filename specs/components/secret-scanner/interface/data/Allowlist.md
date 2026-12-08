# `Allowlist` and `AllowlistProposal`

`<repo_root>/.secret-allowlist.json` (`R-SECRET-012`):

```json
{
  "version": 1,
  "entries": [
    {
      "file": "verification/secret-scanner/generated-test/test_ac_secret_001.py",
      "type": "AWS Access Key",
      "hashed_secret": "sha1:abac545fc3bf803134bc8f78fb6160a5c6a87b26",
      "reason": "planted-fixture"
    }
  ]
}
```

The `sha1:` prefix stops the hex detector flagging the
list. **Shape** (`R-SECRET-012`): both top-level keys and all four entry
keys are always present and no other key appears; nothing is `null`.
`version` is the integer `1`; `entries` a list of entries; `file`,
`type`, `hashed_secret` and `reason` strings, `reason` one of the closed
set `planted-fixture`, `public-constant`. `schemas/allowlist.schema.json`
states this shape (`interface/assets/allowlist.schema.json.md`), each
field alone: which `reason` suits which `file` or `type` is
`R-SECRET-012`'s, not the schema's. A decision with `allowlist_sha256: sha256:<hex>` in its
frontmatter seals it (`R-SECRET-012`, `D195`).

`propose(repo_root)` returns (`R-SECRET-013`):

```json
{
  "allowlist": { "version": 1, "entries": [ "..." ] },
  "ineligible": [ { "file": "gen/foo/config.py", "line": 12, "rule_id": "AWS Access Key" } ]
}
```
