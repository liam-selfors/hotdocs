# AC-PROVCHECK-027

Covers: R-PROVCHECK-009
Kind: generated-test

Fixture and the expected value E: `testing.md`, "The fake `python`
adapter", "A fake asset kind" and "Code and record copies". comp-foo
declares `assets: [fake:static/a.fake]`; the python adapter reports ok
true, and only the fake kind's `provision` reports ok false. The manifest has spec_bundle_hash H,
assets E, and a `verification_report` `{"overall": "pass"}`,
`license_scan` `{"blocked": false}` and `secret_scan`
`{"flagged": false}`; the fake adapter's provision reports ok false and
reason "fake engine is not running", so `prepare`'s
`failure_message` is that reason.

```gherkin
Given that manifest
When check_provenance("comp-foo", "H", {}, repo_root) is called
Then hit is false, reason is "environment unavailable",
  environment_error is "fake engine is not running",
  verification_report is {"overall": "pass"}, license_scan is
  {"blocked": false} and secret_scan is {"flagged": false}

Given that manifest, and gen/foo/foo.py planted after it was written
Then hit is false, reason is "code differs", environment_error is null,
  verification_report is null and code_changes is ["gen/foo/foo.py"]

Given that manifest, and verification/foo/.provenance.json removed
Then reason is "records differ" and environment_error is null
```
