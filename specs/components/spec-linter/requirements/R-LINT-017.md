# R-LINT-017

**R-LINT-017** — The linter MUST verify every `.md` file directly in a
  component's `interface/guarantees/` directory, except a `README.md`,
  has a unique `G-<comp>-NNN` id, its `# G-...` heading equal to its
  filename's stem (D1, as R-LINT-007 does for requirements), and at
  least one RFC 2119 keyword. Files of other types and files in
  subdirectories are ignored, as in R-LINT-007.
