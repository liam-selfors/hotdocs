# R-LINT-007

**R-LINT-007** — The linter MUST verify every `.md` file directly in a
  component's `requirements/` directory, whatever its name (only a
  `README.md` is skipped), has a unique `R-<comp>-NNN` id (matching its
  own filename, per D1) and uses at least one RFC 2119 keyword. Files
  of other types and files in subdirectories are ignored.
