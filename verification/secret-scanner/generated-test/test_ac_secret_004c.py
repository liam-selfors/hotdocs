# hotdocs-criterion: sha256:da4b3d21f95f7869d3e7e7feccc952e334d5672006d2c51226b06c61d9b71252
import urllib.request
from pathlib import Path

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER = (
    "import dataclasses\n"
    "from datetime import datetime, timezone\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "\n"
    "@dataclasses.dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: dict\n"
    "    stored_at: str\n"
    "\n"
    "\n"
    "class Miss:\n"
    "    def __eq__(self, other):\n"
    "        return isinstance(other, Miss)\n"
    "\n"
    "    def __hash__(self):\n"
    "        return 0\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
    "\n"
    "\n"
    "def get(cache_key, *, repo_root=None):\n"
    "    return Miss()\n"
    "\n"
    "\n"
    "def put(cache_key, result, *, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def now_iso():\n"
    "    return datetime.now(timezone.utc).strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


def test_ac_secret_004c_clean_scan_not_notified(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # A clean repository: plain text with nothing secret-like.
    (repo_root / "README.md").write_text("hello world\n", encoding="utf-8")
    src = repo_root / "src"
    src.mkdir()
    (src / "app.py").write_text(
        "def add(a, b):\n    return a + b\n", encoding="utf-8"
    )

    # Fake cache-manager that always misses, so a fresh scan runs.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")

    # Webhook IS configured, so notified can only be false because nothing is due.
    monkeypatch.setenv("VAR_COMPLIANCE_WEBHOOK_URL", "http://127.0.0.1:9/compliance-hook")
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    calls = []

    class _Resp:
        status = 200

        def read(self):
            return b""

        def getcode(self):
            return 200

        def close(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        return _Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    result = secret_scanner.scan(Path(repo_root))

    assert field(result, "matches") == []
    assert field(result, "flagged") is False
    assert field(result, "notified") is False
    assert field(result, "notification_delivery_error") is None
    assert calls == []

    as_dict = result.to_dict()
    assert as_dict["notified"] is False
    assert as_dict["flagged"] is False