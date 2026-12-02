# R-LINT-021

**R-LINT-021** — R-LINT-008 (forward traceability) and R-LINT-009
  (backward traceability) MUST be implemented as the named queries
  `uncovered_requirements` and `dangling_covers` of `sql/rules.sql`
  (`R-LINT-038`) over `graph-query-engine`'s `nodes`/`edges` views — not
  independently-written traversal code. R-LINT-008 fails each
  `uncovered_requirements` row: a `requirement` node that is the target
  of no `covers` edge. R-LINT-009 fails each `dangling_covers` row: a
  `covers` edge whose target is no `requirement` or `capability` node,
  with its source's owner when the source is an `acceptance` or
  `capability_scenario` node, and reports separately whether the target
  looked like an `R-id`, a `P-id`, or neither:

```sql
-- name: uncovered_requirements
SELECT DISTINCT n.id, n.owner_component_id FROM nodes n
WHERE n.kind = 'requirement' AND NOT EXISTS (
  SELECT * FROM edges e WHERE e.edge_type = 'covers' AND e.target_id = n.id)
ORDER BY n.owner_component_id, n.id;

-- name: dangling_covers
SELECT DISTINCT e.source_id, e.target_id, s.owner_component_id FROM edges e
LEFT JOIN (SELECT id, owner_component_id FROM nodes
  WHERE kind IN ('acceptance', 'capability_scenario')) s ON s.id = e.source_id
WHERE e.edge_type = 'covers' AND NOT EXISTS (
  SELECT * FROM nodes t WHERE t.id = e.target_id AND t.kind IN ('requirement', 'capability'))
ORDER BY e.source_id, e.target_id;
```

  Exception: R-LINT-009's line-reporting stays a native scan
  (`nodes`/`edges` don't map a `CS-id` to its `product` doc).
