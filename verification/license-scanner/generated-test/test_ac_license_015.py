# hotdocs-criterion: sha256:cf8e684fa9d155173769c6067fcd76d068b3452cbc64802d3aacd1b2348c6518
import hashlib
import json
import re
from pathlib import Path

import license_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FOO_PY = (
    "def alpha_function(first_value, second_value):\n"
    "    total_amount = first_value + second_value\n"
    "    scaled_amount = total_amount * 7\n"
    "    if scaled_amount > 100:\n"
    "        return scaled_amount - first_value\n"
    "    return scaled_amount + second_value\n"
    "\n"
    "\n"
    "class BetaContainer:\n"
    "    def __init__(self, items, limit):\n"
    "        self.items = list(items)\n"
    "        self.limit = limit\n"
    "\n"
    "    def gamma_method(self, extra):\n"
    "        kept = [item for item in self.items if item < self.limit]\n"
    "        kept.append(extra)\n"
    "        return sorted(kept)\n"
    "\n"
    "    def delta_method(self, factor):\n"
    "        return [alpha_function(item, factor) for item in self.items]\n"
)

VOCAB = [
    "meadow", "lantern", "harbor", "velvet", "orchard", "glacier", "pebble",
    "thunder", "violet", "canyon", "whisper", "saffron", "ember", "falcon",
    "marble", "willow", "nectar", "quarry", "tundra", "breeze", "cobalt",
    "drizzle", "fjord", "garnet",
]


def prose(n_words):
    words = []
    for i in range(n_words):
        words.append(VOCAB[(i * 7 + i // len(VOCAB)) % len(VOCAB)])
    lines = []
    for start in range(0, len(words), 12):
        lines.append(" ".join(words[start:start + 12]) + ".")
    return "\n".join(lines) + "\n"


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'""".*?"""', " ", text, flags=re.S)
    text = re.sub(r"'''.*?'''", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"#[^\n]*", " ", text)
    return text


def window_hashes(text):
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", strip_comments(text))]
    hashes = set()
    for i in range(len(tokens) - 9 + 1):
        joined = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(joined.encode("utf-8")).hexdigest())
    return sorted(hashes)


FAKE_CACHE_MANAGER = (
    "from dataclasses import dataclass\n"
    "from typing import Any\n"
    "\n"
    "\n"
    "class SchemaValidationError(ValueError):\n"
    "    pass\n"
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
    "@dataclass\n"
    "class CacheKey:\n"
    "    spec_bundle_hash: str\n"
    "    gate_inputs_hash: str\n"
    "    gate_version: str\n"
    "    model_pin: str\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class CachedResult:\n"
    "    gate_type: str\n"
    "    payload: Any\n"
    "    stored_at: str\n"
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
    "    import datetime\n"
    "    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


def setup_repo(repo_root, monkeypatch):
    cm = repo_root / "gen" / "cache-manager"
    cm.mkdir(parents=True)
    (cm / "cache_manager.py").write_text(FAKE_CACHE_MANAGER)

    foo = repo_root / "gen" / "foo"
    foo.mkdir(parents=True)
    (foo / "foo.py").write_text(FOO_PY)

    hashes = window_hashes(FOO_PY)
    assert len(hashes) > 10
    corpus = {
        "corpus_version": 1,
        "block_threshold": 0.7,
        "entries": [
            {
                "reference_id": "ref-foo",
                "license_family": "GPL",
                "risk_tier": "low",
                "hashes": hashes,
            }
        ],
    }
    corpus_path = repo_root / "corpus.json"
    corpus_path.write_text(json.dumps(corpus))

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    return foo


def test_excluded_files_do_not_change_score(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    foo = setup_repo(repo_root, monkeypatch)

    before = license_scanner.scan("comp-foo", repo_root)
    assert field(before, "evaluated") is True
    assert field(before, "similarity_score") == 1.0
    assert field(before, "blocked") is True

    text = prose(3000)
    (foo / ".provenance.json").write_text(text)
    (foo / ".overrides.json").write_text("{}")
    pycache = foo / "__pycache__"
    pycache.mkdir()
    (pycache / "foo.cpython-314.pyc").write_text(text)
    dotcache = foo / ".cache"
    dotcache.mkdir()
    (dotcache / "x.py").write_text(text)

    after = license_scanner.scan("comp-foo", repo_root)
    assert field(after, "evaluated") is True
    assert field(after, "blocked") is True
    assert field(after, "similarity_score") == 1.0


def test_declared_asset_is_content(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    foo = setup_repo(repo_root, monkeypatch)

    static = foo / "static"
    static.mkdir()
    (static / "app.js").write_text(prose(300))

    result = license_scanner.scan("comp-foo", repo_root)
    assert field(result, "evaluated") is True
    score = field(result, "similarity_score")
    assert score is not None
    assert score < 1.0