# R-SURF-008

**R-SURF-008** — `check_surface` MUST decide per scope whether a name is
  a dependency (`D460`). A scope is the innermost `def` holding the line,
  or the file outside every function. For each dependency, with module
  name `<module>`, the first of these that applies decides a name in a
  scope:

  1. The scope **loads** the dependency into the name: it holds
     `import <module>` or `import <module>.<sub>` for the name
     `<module>`, or `import <module> as <name>`, at any depth outside
     nested functions, such as inside `try`; or an assignment to the name
     whose right side calls `importlib.import_module(`,
     `module_from_spec(`, `exec_module(` or a function whose name starts
     `_load`, and either the name is `<module>` or that right side holds
     the dependency's slug or module name as a quoted string. It is the
     dependency in that scope, whatever else binds it there:
     `import zed as z` with `z = None` after `except ImportError` leaves
     `z` the dependency.
  2. The scope otherwise binds the name, by an assignment, augmented or
     annotated assignment, parameter, `for` or `with` target,
     `except ... as` name or walrus. The name is not the dependency in
     that scope, even when the file's scope loads it:
     `page_views = tables["page_views"]` then `page_views.c` is no use of
     `page-views`.
  3. In a function, the name is what it is in the file's scope.
  4. In the file's scope, the name is the dependency exactly when it is
     `<module>`.

  So a `mod` loading one dependency in one function and another in a
  second is two aliases.
