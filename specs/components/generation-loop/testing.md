# Testing generation-loop

All are `kind: generated-test`, with stand-ins for every dependency.

Test fixtures: each dependency is a stand-in module at
`<repo_root>/gen/<slug>/<module>.py` (`generator/generator.py`,
`agentic-generator/agentic_generator.py`, `surface-checker/surface_checker.py`,
`verifier-orchestrator/verifier_orchestrator.py`, `test-author/test_author.py`,
`llm-endpoint/llm_endpoint.py`, `llm-vision/llm_vision.py`) providing the names above and recording
each call, with its arguments, to a file.

## Hash values

A test builds every value of 40 or more hex digits in code from one
repeated character, such as `"sha256:" + "a" * 64`, never from mixed
digits, repeated or not: the repository's secret scan reads such a
literal as a secret. The hash of planted bytes is computed from them.
