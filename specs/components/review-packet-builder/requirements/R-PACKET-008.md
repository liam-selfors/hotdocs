# R-PACKET-008

**R-PACKET-008** — "Residual risk" — non-blocking findings still worth a
  human's attention (e.g. a component whose `mutation_score` is below
  `1.0` even though its `overall` result still reads `"pass"`) — MUST
  be its own section, distinct from pass/fail results. That example's
  message is `mutation_score <score> < 1.0 despite overall=pass`. Sourced
  entirely from `provenance-tracker`'s own `verification_report`
  (`R-PACKET-011`) — never a metric, such as a size-cap measure, that no field this component actually reads
  ever carries.
