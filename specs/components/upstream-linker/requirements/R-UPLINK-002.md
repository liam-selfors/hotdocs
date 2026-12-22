# R-UPLINK-002

**R-UPLINK-002** — `qualified_dependencies(repo_root)` MUST return a
  dict mapping each `depends_on` entry that is a string containing `:`,
  exactly as written, to the sorted list of the files that list it,
  each `specs/components/<dir>/component.md`; the dict's keys are in
  sorted order. It reads every `<repo_root>/specs/components/<dir>/component.md`
  and takes `depends_on` from its frontmatter, the text between the
  file's first line `---` and the next line `---`, parsed with
  `yaml.safe_load`. A file with no frontmatter, frontmatter that does
  not parse or is not a mapping, or a `depends_on` that is not a list
  contributes nothing. No `specs/components/` gives `{}`.
