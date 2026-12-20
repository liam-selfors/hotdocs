# R-UPLINK-001

**R-UPLINK-001** — `load_upstreams(repo_root)` MUST read
  `<repo_root>/hotdocs.toml` with `tomllib` and return its `upstream`
  tables as a list of `{"name": ..., "distribution": ...}` dicts in
  file order (`D415`). No file, or a file with no `upstream` key, gives
  `[]`. Every other table of the file is ignored. It raises
  `UpstreamError` with the first message that applies, entries taken in
  order and `<n>` an entry's position from 1:

  1. the file does not parse: `hotdocs.toml is not valid TOML: <the
     TOMLDecodeError's str>`;
  2. `upstream` is not a list whose every item is a table:
     `hotdocs.toml: upstream must be a list of [[upstream]] tables`;
  3. an entry whose keys are not exactly `name` and `distribution`, or
     with either value not a non-empty string:
     `hotdocs.toml: upstream entry <n> needs exactly a name and a distribution`;
  4. a `name` that does not match `[a-z][a-z0-9]*(-[a-z0-9]+)*` in
     full, or is `hotdocs`:
     `hotdocs.toml: upstream name '<name>' is not valid`;
  5. a `name` an earlier entry has:
     `hotdocs.toml: upstream '<name>' is declared twice`.
