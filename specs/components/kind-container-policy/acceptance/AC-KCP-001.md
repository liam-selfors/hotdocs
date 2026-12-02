# AC-KCP-001

Covers: R-KCP-001
Kind: generated-test

```gherkin
Given the module kind_container_policy and its source, read from
  Path(kind_container_policy.__file__) and parsed with ast.parse
When its names and every Import and ImportFrom node are examined
Then KIND == "container-policy",
  GATE_VERSION == "kind-container-policy@1.0.0",
  CONTAINER_ENGINES == ("podman", "docker"),
  PROBE_IMAGE == "docker.io/library/python:3.13-slim",
  TIMEOUT_SECONDS == 30, AssetError is a subclass of Exception with
  str(AssetError("x")) == "x", and no imported module name, before its
  first ".", is socket, http, urllib, requests or one starting "hotdocs"
```
