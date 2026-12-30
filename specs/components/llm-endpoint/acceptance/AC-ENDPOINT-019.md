# AC-ENDPOINT-019

Covers: R-ENDPOINT-007
Kind: generated-test

```gherkin
Given a temporary directory holding real/shared.toml with the text
  "[llm]\nprovider = \"openai\"\nmodel = \"m\"\n", and
  project/hotdocs.toml, a symbolic link to ../real/shared.toml
When save_config(<project/hotdocs.toml>, "ollama", "llama3.2") is called
Then project/hotdocs.toml is still a symbolic link whose target reads
  "../real/shared.toml", load_config on real/shared.toml returns
  provider "ollama" and model "llama3.2", and real/ and project/ each
  hold exactly one entry
```
