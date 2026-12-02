# R-GRAPH-011

**R-GRAPH-011** — The declared asset `schemas/graph.schema.json` MUST be
  the JSON Schema `interface/assets/graph.schema.json.md` states, place by
  place, and nothing more, so it accepts exactly the shape
  `interface/data/CorpusGraph.md` gives (`D406`). Every graph
  `write_corpus_graph` writes, read back with `json.loads`, MUST validate
  against it with no error.
