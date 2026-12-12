# R-PROVCHECK-014

**R-PROVCHECK-014** — `check_provenance`'s result MUST carry
  `environment_changes`, a list of strings (`D412`). It is `[]` unless
  `reason` is `environment differs`. Then it lists every difference
  between the manifest's and the current `assets` entries, in order,
  followed by every difference between their `drivers` entries, in
  order. Entries are compared position by position, which
  `R-PROVCHECK-010` already lines up. An asset's label is its `kind`
  when its `path` is `"."`, and its `path` otherwise. A driver's label
  is its `name`. For one entry pair, manifest `m` and current `c`, the
  lines are, in this order:

  1. `<label>: adapter changed` when `adapter_sha256` differs;
  2. `<label>: lockfile changed` when `lockfile_sha256` differs;
  3. for each key `k` of either side's `versions`, sorted (a
     `versions` that is not an object counts as `{}`), when the two
     values differ:
     - when both values are objects, one line for each name in either,
       sorted, whose values differ:
       - `<label>: <name> <old> -> <new>`;
       - `<label>: <name> added (<new>)` when the manifest lacks it;
       - `<label>: <name> removed (<old>)` when the current value
         lacks it;
     - `<label>: <k> <old> -> <new>` when both are strings;
     - `<label>: <k> changed` otherwise, as when one side holds
       `D345`'s whole-environment hash and the other an object of
       package versions (`D410`), or one side lacks `k`.

  A value is written as itself when it is a string, else as
  `json.dumps` of it. `current_provenance_key` is unchanged.
