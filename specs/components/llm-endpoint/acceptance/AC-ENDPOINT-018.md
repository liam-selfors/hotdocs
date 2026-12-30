# AC-ENDPOINT-018

Covers: R-ENDPOINT-007
Kind: generated-test

In every scenario <dir> is an empty temporary directory at the start.

```gherkin
Given <dir>/hotdocs.toml holding
  "[llm]\nprovider = \"openai\"\nmodel = \"m\"\n\n[other]\nkey = 1\n",
  and os.replace patched to raise OSError("disk full")
When save_config(<dir>/hotdocs.toml, "ollama", "llama3.2") is called
Then it raises OSError, the file's bytes are unchanged, and hotdocs.toml
  is the only entry in <dir>

Given <dir> with no file, and os.replace patched the same way
When save_config(<dir>/hotdocs.toml, "ollama", "llama3.2") is called
Then it raises OSError and <dir> is still empty

Given the first scenario's file with its mode set to 0o640, and nothing
  patched
When save_config(<dir>/hotdocs.toml, "ollama", "llama3.2") is called
Then load_config on it returns provider "ollama" and model "llama3.2",
  its text still holds "[other]\nkey = 1", its permission bits are 0o640,
  and hotdocs.toml is the only entry in <dir>
```
