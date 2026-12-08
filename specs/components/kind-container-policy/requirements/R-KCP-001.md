# R-KCP-001

**R-KCP-001** — The module MUST define `KIND = "container-policy"`,
`GATE_VERSION = "kind-container-policy@1.0.0"`,
`CONTAINER_ENGINES = ("podman", "docker")`,
`PROBE_IMAGE = "docker.io/library/python:3.13-slim"`,
`TIMEOUT_SECONDS = 30` and `class AssetError(Exception)`, the one
exception type `asset_runner`'s callable raises. It MUST make no model
call, start no process but the engine (`interface/library.md`), and
import nothing from `hotdocs` or from any other component.
