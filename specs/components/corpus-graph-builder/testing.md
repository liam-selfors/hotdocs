# Testing corpus-graph-builder

Tests use the real `graph-query-engine` and write no
stand-in for it: with no `gen/graph-query-engine/` under a test's
`repo_root` it comes from the tool root.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, never from mixed
digits, repeated or not: the repository's secret scan reads such a
literal as a secret. The hash of planted bytes is computed from them.
