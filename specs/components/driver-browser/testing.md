# Testing driver-browser

Provisioning downloads Playwright and Chromium, so every test shares
one environment, built once per machine: a session-scoped fixture calls
`provision(Path.home() / ".cache" / "hotdocs-test")` and skips nothing
when it fails, failing instead with its `reason`. Each test then calls
`open_session(Path.home() / ".cache" / "hotdocs-test", tmp_path)`, and
`close()` in a `finally`.

Pages are written under `tmp_path` by the test itself, each a complete
HTML document with any script inline. A loopback server is
`http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)` started in
a thread, serving a directory under `tmp_path`, and shut down in a
`finally`. No test reaches any host but loopback.

**Image bytes.** A test that needs an image file builds its bytes in
code, never from a hex or base64 literal (the repository's secret scan
reads long literals as secrets):

```python
import struct, zlib

def png_bytes(rgb=(220, 30, 30)):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" + bytes(rgb))) + chunk(b"IEND", b""))
```
