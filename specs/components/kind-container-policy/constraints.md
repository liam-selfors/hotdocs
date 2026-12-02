# Kind container-policy — Non-Functional Constraints

- **Standard library only.** The module imports nothing outside
  Python's standard library, never `hotdocs` code.
- **The engine is the only program.** The module starts no process but
  the engine, and opens no network connection itself; the engine's
  `pull` is the one step that may reach the network.
- **No JavaScript-shaped strings.** The probe program is Python held in
  the module; no `str` constant of the module both matches
  `\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s` and contains `;` or `{`
  while being 200 characters or longer, so verification never mistakes
  it for JavaScript outside an asset.
- **Clean up.** Every temporary `<root>` is removed before `run`
  returns or raises, and a container outliving the time limit is
  removed with `<engine> rm --force <name>`.
