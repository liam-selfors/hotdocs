# Testing llm-vision

All are `kind: generated-test`.

**A PNG.** A test writes each image it needs under `tmp_path` with this
helper, never a byte literal:

```python
import struct, zlib

def png(path, rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    body = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))
    path.write_bytes(body)
    return path
```

**Resolution.** A test leaves `repo_root` `None`, unsets
`VAR_HOTDOCS_CONFIG` and runs from a fresh empty directory, so
`load_config()` returns `None` and a `<provider>:<model>` string takes
`PROVIDERS`' defaults; it sets the key variable (`ANTHROPIC_API_KEY`,
`OPENAI_API_KEY`) with `monkeypatch.setenv` to `"k"`, or deletes it.

**HTTP.** A test replaces `urllib.request.urlopen` with a function that
records each `Request`'s URL, headers (read case-insensitively) and
decoded JSON body and returns a scripted reply: an object usable as a
context manager whose `.read()` returns the reply document as UTF-8 JSON
bytes, or raises a scripted exception.

**A fake `claude`.** An executable Python script under `tmp_path` whose
path is passed as `claude_command`: a file starting `#!<sys.executable>`
with its executable bit set. It writes its argv (a JSON list), its whole
standard input, and `os.environ.get("ANTHROPIC_API_KEY")` (JSON) to three
files beside it. Unless a criterion scripts it otherwise, it then prints
the stream-json lines
`{"type": "assistant", "message": {"content": [{"type": "text", "text": "<reply>"}]}}`
and `{"type": "result", "subtype": "success", "is_error": false, "result": "<reply>"}`
and exits `0`; a scripted fake prints exactly the standard output and
standard error lines its criterion gives and exits with its code.

**A config.** A criterion that needs one writes `hotdocs.toml` in the
fresh directory the test runs from, holding exactly the `[llm]` table it
gives, for example `[llm]`, `provider = "claude-cli"`, `model = "opus-x"`,
`auth = "login"`, one per line.
