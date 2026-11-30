# Library

One module file, `llm_vision.py`, never a package.

```
complete_with_images(prompt: str, images: list[Path], model: str, *,
                     repo_root: Path = None, claude_command: str = "claude",
                     backend=None) -> VisionResponse
SUPPORTED_PROVIDERS: tuple[str, ...]  # ("anthropic", "openai", "openai-compatible", "claude-cli")
MAX_IMAGES: int                        # 8
MAX_IMAGE_BYTES: int                   # 5000000
```

`images` are PNG files, sent in the order given, before the prompt's
text. `model` is a model string (`llm-endpoint`'s `R-ENDPOINT-002`),
resolved with `llm-endpoint`'s `resolve_provider(model, load_config())`,
`load_config` called with no argument; the API key is read from the
environment variable the resolved `api_key_env` names. `llm-endpoint`
is loaded from `<repo_root>/gen/llm-endpoint/llm_endpoint.py` when
`repo_root` is given and that file exists, else from the same path under
the tool root, the parent of the nearest directory named `gen` above
this module's own file (`D199`). `ModelResolutionError` from it
propagates. `claude_command` is the `claude-cli` command, run as argv[0]
exactly as given.

`backend` — omitted, a real provider is used; a callable
`backend(prompt, images, model) -> str` bypasses resolution and every
request, for tests, its return value being the reply text.

Every HTTP request is `urllib.request.urlopen(request, timeout=<seconds>)`,
looked up on the `urllib.request` module when the call is made, its reply
used only as a context manager and through `.read()`; an error status
arrives as `urllib.error.HTTPError`, a timeout as `socket.timeout`,
`TimeoutError` or a `URLError` wrapping one, and any other failure as
`URLError` or `OSError`. The command runs through `subprocess.run` with
the resolved `timeout_seconds`.

Implements: `specs/architecture/claude-cli-adapter.md`
