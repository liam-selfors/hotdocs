# AC-PROVCHECK-020

Covers: R-PROVCHECK-014
Kind: generated-test

Fixture, P, E, DR and the fake `python` adapter: `testing.md`. The fake
`python` adapter reads `versions` from its side file, as the fake kind
does. comp-foo declares no assets and the driver `fake`. The manifest
has spec_bundle_hash H, gate_versions {} and drivers [DR].

```gherkin
Given the manifest's assets [dict(P, versions={"python": "3.12.4",
  "packages": {"a": "1.0", "b": "2.0"}})]
And the python adapter's versions {"python": "3.12",
  "packages": {"b": "2.1", "c": "0.1"}}
When check_provenance("comp-foo", "H", {}, repo_root) is called
Then hit is false, reason is "environment differs", and
  environment_changes is exactly ["python: a removed (1.0)",
  "python: b 2.0 -> 2.1", "python: c added (0.1)",
  "python: python 3.12.4 -> 3.12"]

Given the manifest's assets [P] (packages PK, a string)
And the python adapter's versions {"python": "3.12.4",
  "packages": {"pytest": "9.2.0"}}
When check_provenance is called
Then reason is "environment differs" and environment_changes is
  exactly ["python: packages changed"]

Given the manifest's assets [P], the adapter reporting P's versions,
  and a comment line appended to driver_fake.py
When check_provenance is called
Then reason is "environment differs" and environment_changes is
  exactly ["fake: adapter changed"]

Given nothing changed
When check_provenance is called
Then hit is true and environment_changes == []

Given a manifest with no drivers field
When check_provenance is called
Then reason is "drivers differ" and environment_changes == []
```
