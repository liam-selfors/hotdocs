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

-- name: covered_targets
SELECT DISTINCT target_id FROM edges WHERE edge_type = 'covers' ORDER BY target_id;
