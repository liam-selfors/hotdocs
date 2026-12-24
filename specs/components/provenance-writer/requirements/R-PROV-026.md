# R-PROV-026

**R-PROV-026** — Every manifest `write_provenance` writes MUST have
  `depends_on`: the ids in the frontmatter `depends_on` of
  `<repo_root>/specs/components/<slug>/component.md`, read with
  `yaml.safe_load` when it writes, de-duplicated and sorted; `[]` when
  that file, its frontmatter or the key is absent (`D454`). It records
  the spec the code was made from, so a later check compares against it
  whether or not the manifest has been committed.
