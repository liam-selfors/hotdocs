# R-LINT-031

**R-LINT-031** — For every component with a CLI document under
  `interface/`, the linter MUST warn unless one of that component's
  requirements cites that document by its relative path and a
  criterion covers that requirement: its id is a row of the named
  query `covered_targets` of `sql/rules.sql` (`R-LINT-038`):

```sql
-- name: covered_targets
SELECT DISTINCT target_id FROM edges WHERE edge_type = 'covers' ORDER BY target_id;
```

  The finding names the component id (`comp-<slug>`) and points at
  `specs/architecture/acceptance-criteria.md`. Warn only (`D162`).
