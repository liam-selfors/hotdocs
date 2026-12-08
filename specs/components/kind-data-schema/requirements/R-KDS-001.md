# R-KDS-001

**R-KDS-001** — The module MUST define `KIND = "data-schema"`,
`GATE_VERSION = "kind-data-schema@1.0.0"` and
`class AssetError(Exception)`, the one exception type `asset_runner`'s
callable raises. It MUST make no model call, start no process, open no
network connection and import nothing from `hotdocs` or from any other
component.
