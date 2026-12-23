# hotdocs-criterion: sha256:0448ba7bf41083ea8bfeb6d4fad0886caaa0bf8e0e64ae0f52170d7f2911c6fe
"""AC-LICENSE-016 (covers R-LICENSE-012).

A component's shared fixtures, each ``*.py`` file directly in
``specs/components/<component>/acceptance/fixtures/``, are part of the
content the license scanner windows and scores: with a fixture whose
windows are all in the corpus, the score rises above 0.3; without the
fixtures directory, the same generated code scores below 0.1.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

import license_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


def window_hashes(text):
    # The test's own texts hold no comments or string blocks, so stripping
    # is a no-op; tokenize, lowercase, and hash each 9-token window.
    tokens = [t.lower() for t in TOKEN_RE.findall(text)]
    hashes = set()
    for i in range(len(tokens) - 8):
        joined = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(joined.encode("utf-8")).hexdigest())
    return hashes


def make_function(func_name, prefix):
    # 3 tokens (def, name, return) + 297 unique identifiers = 300 tokens.
    names = [prefix + str(i) for i in range(297)]
    lines = ["def " + func_name + "():", "    return ["]
    for n in names:
        lines.append("        " + n + ",")
    lines.append("    ]")
    return "\n".join(lines) + "\n"


FOO_TEXT = make_function("unrelated_foo_func", "zqfoo")
HELPER_TEXT = make_function("shared_helper_func", "xkhelper")


FAKE_CACHE_MANAGER = (
    "from dataclasses import dataclass\n"
    "from datetime import datetime, timezone\n"
    "from pathlib import Path\n"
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
    "    payload: dict\n"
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
    "    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {'entry_count': 0}\n"
)


def build_repo(repo_root, with_fixtures):
    repo_root.mkdir(parents=True, exist_ok=True)

    # Fake cache-manager that always misses, so every scan is fresh.
    cm_dir = repo_root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER)

    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )

    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / "foo.py").write_text(FOO_TEXT)

    if with_fixtures:
        fixtures = comp_dir / "acceptance" / "fixtures"
        fixtures.mkdir(parents=True)
        (fixtures / "helper.py").write_text(HELPER_TEXT)

    corpus = {
        "corpus_version": 1,
        "block_threshold": 0.9,
        "entries": [
            {
                "reference_id": "ref-helper",
                "license_family": "GPL",
                "risk_tier": "low",
                "hashes": sorted(window_hashes(HELPER_TEXT)),
            }
        ],
    }
    corpus_path = repo_root / "corpus.json"
    corpus_path.write_text(json.dumps(corpus))
    return corpus_path


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


def test_sanity_of_constructed_texts():
    assert len(TOKEN_RE.findall(FOO_TEXT)) == 300
    assert len(TOKEN_RE.findall(HELPER_TEXT)) == 300
    assert not (window_hashes(FOO_TEXT) & window_hashes(HELPER_TEXT))


def test_shared_fixture_counts_toward_similarity(tmp_path, monkeypatch):
    repo_root = tmp_path / "with_fixtures"
    corpus_path = build_repo(repo_root, with_fixtures=True)
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))

    result = license_scanner.scan("comp-foo", repo_root)

    assert field(result, "evaluated") is True
    score = field(result, "similarity_score")
    assert score is not None
    assert score > 0.3


def test_without_fixtures_directory_score_is_low(tmp_path, monkeypatch):
    repo_root = tmp_path / "without_fixtures"
    corpus_path = build_repo(repo_root, with_fixtures=False)
    assert not (
        repo_root / "specs" / "components" / "foo" / "acceptance" / "fixtures"
    ).exists()
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))

    result = license_scanner.scan("comp-foo", repo_root)

    assert field(result, "evaluated") is True
    score = field(result, "similarity_score")
    assert score is not None
    assert score < 0.1