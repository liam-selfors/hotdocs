# Upstream Linker — Non-Functional Constraints

- **No model call and no network access** of its own. `sync` may reach
  the network only through `kind-python`'s `provision`, which installs
  the project's lock.
- **Never imports an upstream.** An upstream's distribution is read
  only by the python environment's interpreter, in a subprocess
  (`R-UPLINK-004`), so `hotdocs` installed outside that environment
  behaves the same.
- **Deterministic.** Shim text depends only on the upstream's name, its
  distribution and the component's slug: no path, no version, no date.
- **Standard library and PyYAML only.**
