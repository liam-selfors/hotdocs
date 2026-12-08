# AC-AGENT-011

Covers: R-AGENT-009
Kind: generated-test

```gherkin
Given a generator stand-in, an engine stand-in with <tmp>/NO_IMAGE and
  <tmp>/BUILD_FAILS present, and a loop stand-in that records whether
  it was called
When generate_agentic(bundle for comp-widget, "m", repo_root=<tmp>/repo)
  is called, repo_root holding no gen/kind-python/ (so the interpreter
  is the test's own sys.executable)
Then model_call_error is {"category": "environment", "message":
  "agentic sandbox: image build failed: boom"}, mode is "agentic",
  turns is 0, tool_calls is 0, and the loop stand-in was never called;
  containerfile.log holds exactly
  "FROM docker.io/library/python:<M>.<m>-slim\nRUN pip install --no-cache-dir pytest==<v>\n",
  <M>.<m> being sys.version_info's first two numbers and <v>
  pytest.__version__; engine.log's lines include ["image", "inspect",
  "localhost/hotdocs-agent:<h>"] and then ["build", "--tag",
  "localhost/hotdocs-agent:<h>", "--file", <d> + "/Containerfile", <d>],
  <h> the first 12 hex digits of the SHA-256 of that text encoded UTF-8;
  and <d> no longer exists

Given the same stand-ins with neither NO_IMAGE nor BUILD_FAILS present
When generate_agentic is called
Then engine.log holds no line whose first element is "build", and the
  loop stand-in was called once
```
