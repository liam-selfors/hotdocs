---
id: arch-stand-in-shapes
title: What a stand-in for a gate's dependency returns
status: draft
owners: [pipeline-team]
depends_on: []
---

# What a stand-in for a gate's dependency returns

## Purpose

`provenance-checker`, `provenance-tracker` and `component-gate-runner`
are tested with stand-ins for each other and for the scanners and the
verifier. A stand-in has the real result's fields, with the real types,
so correct code never meets a value the real dependency can't give.

## The rule

A stand-in returns every field below. A criterion names only the fields
it is about, also when it gives a result as a literal such as
`{"overall": "pass"}` or `{"blocked": false}`: those fields have the
criterion's values and every other field the value below. Where a
criterion expects such a result handed on, the expected value is the
whole result the stand-in returned.

A field is `None` only where it is `None` below, or where a criterion
says so.

- **V**, a `VerificationReport`: `component_id` the id asked for,
  `criteria` `[]`, `requirement_results` `{}`, `interface_drift`
  `False`, `interface_drift_findings` `[]`, `mutation_score` `1.0`,
  `mutation_error` `None`, `mutation_threshold` `0.8`,
  `mutation_mutants` `10`, `mutation_killed` `10`, `mutation_survivors`
  `[]`, `assets` `[]`, `drivers` `[]`, `containment`
  `"contained by the caller"`, `overall` `"pass"`. An entry of
  `criteria` has `id`, `covers`, `kind` and `result`; one that is
  `"fail"` also `failure_detail` (`message`, `expected`, `actual`) and
  `failure_origin` (`"implementation"`).
- **L**, a `LicenseScanResult`: `component_id`, `gate_version` `"ls@1"`,
  `evaluated` `False`, `reason` `"no-reference-corpus"`,
  `similarity_score` `None`, `block_threshold` `None`, `blocked`
  `False`, `matches` `[]`, `notified` `False`,
  `notification_delivery_error` `None`, `cache_hit` `False`.
- **S**, a `SecretScanResult`: `scope` `"full"`, `gate_version`
  `"ss@1"`, `flagged` `False`, `matches` `[]`, `allowed` `[]`,
  `digests` `[]`, `unused_allowlist_entries` `[]`, `notified` `False`,
  `notification_delivery_error` `None`, `cache_hit` `False`.
- **A key**, a `ProvenanceKey`: `spec_bundle_hash` `"sha256:h"`,
  `spec_bundle_parts` `{"spec": "sha256:s", "dependency_code":
  "sha256:d"}`, `gate_versions` `{"verifier": "v@1"}`, `assets` `[]`,
  `drivers` `[]`, `indirect_code` `{}`, `testing_hash` `"sha256:e"`.
  `testing_hash` is a string also for a component without a
  `testing.md`.
- **A hit**, a `ProvenanceCheckResult`: `hit` `True`, `reason` `None`,
  `verification_report` V, `license_scan` L, `secret_scan` S,
  `environment_changes` `[]`, `environment_error` `None`,
  `code_changes` `[]`, `notes` `[]`. **A miss** has `hit` `False`, a
  `reason` string, and `None` for the report and both scans, but on
  `environment unavailable`, which has all three as a hit does.
- **A loop result**, an `AttemptLoopResult`: `passed` `True`,
  `stop_reason` `"passed"`, `attempts` one entry (`number` `1`,
  `outcome` `"passed"`, `retry_feedback` `[]`, `error_category` `None`,
  `surface_ok` `True`, `overall` `"pass"`, `failed_requirements` `[]`,
  `transcript_sha256` `None`, `reauthored_tests` `[]`),
  `verification_report` V, `surface_report` `{"ok": True, "findings":
  []}`, and `generation_result` with `component_id`, `spec_bundle_hash`
  `"sha256:h"`, `model` `"m"`, `prompt_version` `"v1"`, `cache_hit`
  `False`, `files` `{"foo.py": "x = 1\n"}`, `model_call_error` `None`,
  `refused` `None`, `retry_feedback` `None`, `mode` `"single"`,
  `transcript_sha256` `None`, `turns` `1`, `tool_calls` `0` and
  `isolation` `None`.
- **A sealed key**, a `SealedKey`: `owners` `["pipeline-team"]`,
  `source_path` `"pipeline/<slug>/"`, `source_hash` `"sha256:k"`,
  `verifier_version` `"verifier-orchestrator@2.0.0"`. A
  **`SealedCheckResult`** that hits: `hit` `True`, `sealed` `True`,
  `reason` `None`, `verification_report` `{"overall": "pass"}`,
  `license_scan` `None`, `secret_scan` `None`, and the key's `owners`,
  `source_hash` and a `written_at` string.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, or `"sha256:" + "A" * 64`
for one in uppercase, never from mixed digits, repeated or not: the
repository's secret scan reads such a literal as a secret. The hash of
planted bytes is computed from them.
