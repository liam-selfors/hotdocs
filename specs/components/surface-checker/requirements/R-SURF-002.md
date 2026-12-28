# R-SURF-002

**R-SURF-002** — For each direct dependency in `depends_on`,
  `check_surface` MUST collect the names the candidate's `.py` files
  (outside `__pycache__`) use on it, from each file's syntax tree
  (`ast.parse`) and never from its text (`D362`): the `attr` of every
  `ast.Attribute` node whose `value` is an `ast.Name` with id `<alias>`.
  `bar.py` inside a string literal, or `bar.x` in a comment or a
  docstring, is no use; a file that does not parse gives no names.
  `<alias>` is the dependency's module
  name or a name assigned on a line whose right side both calls one of
  `importlib.import_module(`, `module_from_spec(`, `exec_module(` or a
  function whose name starts `_load`, and contains the dependency's slug
  or module name as a quoted string; names starting `__` are ignored.
  An alias assigned inside a function body applies only to uses in that
  function (the innermost `def` holding the line); one assigned outside
  every function applies to the whole file, so a local `mod` that loads
  one dependency in one function and another in a second is two aliases.
  The module name is not the dependency in a scope (the innermost
  `def`, or the file outside every function) that binds it, by an
  assignment, augmented or annotated assignment, parameter, `for` or
  `with` target, `except ... as` name or walrus, when none of those
  bindings' right sides calls one of the loading functions above
  (`D460`): `page_views = tables["page_views"]` then `page_views.c` is no
  use of `page-views`. A function that binds it nowhere follows the
  file's scope.
  It MUST then check, in one subprocess of `R-SURF-006`'s interpreter
  importing the dependency's module, each name with `hasattr`, or as an importable submodule
  `<module>.<name>`. Each missing name gives one `dependency_name`
  finding, `<dep-slug> has no <name>, which the candidate uses`, and no other finding. A dependency whose module does not import is skipped. Names the module has are then checked against its documented interface (`R-SURF-007`): a dependency with no `.md` file under `specs/components/<dep-slug>/interface/` gets no finding for them.
