# AC-UPLINK-002

Covers: R-UPLINK-001
Kind: generated-test

Each case writes `hotdocs.toml` with the text shown and expects
`load_upstreams(repo_root)` to raise `UpstreamError` with exactly the
message shown, or one starting with it where the case says "starts".

```gherkin
Given 'upstream = [\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with a message starting "hotdocs.toml is not valid TOML: "

Given 'upstream = "dmt"\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream must be a list of [[upstream]] tables"

Given 'upstream = ["dmt"]\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream must be a list of [[upstream]] tables"

Given '[[upstream]]\nname = "up"\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream entry 1 needs exactly a name and a distribution"

Given '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n\n[[upstream]]\nname = "b"\ndistribution = "x"\npath = "../b"\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream entry 2 needs exactly a name and a distribution"

Given '[[upstream]]\nname = "up"\ndistribution = ""\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream entry 1 needs exactly a name and a distribution"

Given '[[upstream]]\nname = "up"\ndistribution = 3\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream entry 1 needs exactly a name and a distribution"

Given a name of "Up", then "a--b", then "9a", then "a-", then "hotdocs",
  each with distribution "x"
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream name '<that name>' is not valid" each time

Given '[[upstream]]\nname = "up"\ndistribution = "a"\n\n[[upstream]]\nname = "up"\ndistribution = "b"\n'
When load_upstreams(repo_root) is called
Then it raises UpstreamError with "hotdocs.toml: upstream 'up' is declared twice"
```
