# R-SURF-002

**R-SURF-002** — For each direct dependency in `depends_on`,
  `check_surface` MUST collect the names the candidate's `.py` files
  (outside `__pycache__`) use on it, from each file's syntax tree
  (`ast.parse`) and never from its text (`D362`): the `attr` of every
  `ast.Attribute` node whose `value` is an `ast.Name` with id `<alias>`.
  `bar.py` inside a string literal, or `bar.x` in a comment or a
  docstring, is no use; a file that does not parse gives no names.
  `<alias>` is a name that `R-SURF-008` reads as the dependency in the
  use's scope; names starting `__` are ignored.
  It MUST then check, in one subprocess of `R-SURF-006`'s interpreter
  importing the dependency's module, each name with `hasattr`, or as an importable submodule
  `<module>.<name>`. Each missing name gives one `dependency_name`
  finding, `<dep-slug> has no <name>, which the candidate uses at <file>:<line>`, and no other finding.
  `<file>` is the path relative to the candidate's directory, with `/`,
  and `<line>` the 1-based line of the `ast.Attribute` node (`lineno`),
  of the name's first use: files in ascending order of `<file>` as a string, then the lowest line. A dependency whose module does not import is skipped. Names the module has are then checked against its documented interface (`R-SURF-007`): a dependency with no `.md` file under `specs/components/<dep-slug>/interface/` gets no finding for them.
