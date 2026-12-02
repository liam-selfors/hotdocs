# R-LINT-020

**R-LINT-020** — R-LINT-003 (reference resolution), R-LINT-004 (acyclic
  `depends_on`), and R-LINT-018 (`depends_on_guarantees` resolution) MUST
  be implemented as these named queries of `sql/rules.sql`
  (`R-LINT-038`) over the `nodes`/`edges` views named in
  `specs/architecture/graph-query-engine.md`'s "Query surface" section —
  not independently-written frontmatter parsing or traversal code.
  R-LINT-003 reads `deprecated_status` and `reference_edges`, R-LINT-004
  `dependency_cycles` (each row a pair on one cycle), R-LINT-018
  `guarantee_references`:

```sql
-- name: deprecated_status
SELECT id, bool_or(coalesce(status, '') = 'deprecated') AS deprecated
FROM nodes GROUP BY id ORDER BY id;

-- name: reference_edges
SELECT DISTINCT source_id, edge_type, target_id FROM edges
WHERE edge_type IN ('depends_on', 'realizes', 'uses_var')
ORDER BY source_id, edge_type, target_id;

-- name: dependency_cycles
WITH RECURSIVE dep AS (
  SELECT source_id AS s, target_id AS t FROM edges WHERE edge_type = 'depends_on'
),
reach(s, t) AS (
  SELECT s, t FROM dep
  UNION
  SELECT r.s, d.t FROM reach r, dep d WHERE r.t = d.s
)
SELECT a.s, a.t FROM reach a JOIN reach b ON a.s = b.t AND a.t = b.s
ORDER BY a.s, a.t;

-- name: guarantee_references
SELECT DISTINCT e.source_id, e.target_id, g.id AS guarantee_id, g.owner_component_id,
  EXISTS (SELECT * FROM edges d WHERE d.edge_type = 'depends_on'
    AND d.source_id = e.source_id AND d.target_id = g.owner_component_id) AS listed
FROM edges e LEFT JOIN (SELECT id, owner_component_id FROM nodes
  WHERE kind = 'guarantee') g ON g.id = e.target_id
WHERE e.edge_type = 'depends_on_guarantees'
ORDER BY e.source_id, e.target_id;
```

  R-LINT-008/009 are `R-LINT-021`'s. Exception (D13): `nodes`/`edges`
  are component-level only, so R-LINT-003/004 each keep one native
  residual check for `architecture`-doc `depends_on`.
