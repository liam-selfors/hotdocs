# hotdocs-criterion: sha256:4701abcc8136552b8da75769b862f7e3500e7e21bc4f0734bca17b4bba091a8c
"""AC-SECRET-007: a full scan produces exactly one SecretScanResult (R-SECRET-007)."""

import dataclasses
import json
import urllib.request

import pytest

import secret_scanner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FAKE_CACHE_MANAGER = (
    "import dataclasses\n"
    "import datetime\n"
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
    "    now = datetime.datetime.now(datetime.timezone.utc)\n"
    "    return now.strftime(" + repr("%Y-%m-%dT%H:%M:%SZ") + ")\n"
    "\n"
    "\n"
    "def stats(*, repo_root=None):\n"
    "    return {" + repr("entry_count") + ": 0}\n"
)


def _no_network(*args, **kwargs):
    raise AssertionError("no webhook call is expected in this test")


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    monkeypatch.chdir(tmp_path)

    cache_dir = tmp_path / "gen" / "cache-manager"
    cache_dir.mkdir(parents=True)
    (cache_dir / "cache_manager.py").write_text(FAKE_CACHE_MANAGER, encoding="utf-8")

    (tmp_path / "README.md").write_text("A plain project with nothing secret.\n", encoding="utf-8")
    src = tmp_path / "src"
    src.mkdir()
    (src / "app.py").write_text("def greet(name):\n    return 'hello ' + name\n", encoding="utf-8")
    return tmp_path


def _assert_single_full_result(result):
    assert result is not None
    assert not isinstance(result, (list, tuple, set, dict))
    assert not hasattr(result, "__next__"), "scan must return one result, not an iterator"
    assert dataclasses.is_dataclass(result) and not isinstance(result, type)
    assert type(result).__name__ == "SecretScanResult"
    assert field(result, "scope") == "full"

    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    assert as_dict["scope"] == "full"
    assert isinstance(as_dict["matches"], list)
    assert as_dict["flagged"] is (len(as_dict["matches"]) > 0)


def test_library_full_scan_returns_exactly_one_result(repo_root):
    result = secret_scanner.scan(repo_root)
    _assert_single_full_result(result)


def test_repeated_full_scans_each_return_exactly_one_result(repo_root):
    first = secret_scanner.scan(repo_root)
    second = secret_scanner.scan(repo_root)
    _assert_single_full_result(first)
    _assert_single_full_result(second)
    assert first is not second


def test_cli_full_scan_prints_exactly_one_result_document(repo_root, capsys):
    code = secret_scanner.main(["--repo-root", str(repo_root), "--format=json"])
    captured = capsys.readouterr()
    assert code in (0, 1)

    out = captured.out.strip()
    assert out, "json format must print the SecretScanResult"
    # json.loads rejects trailing data, so this succeeding means exactly one document.
    document = json.loads(out)
    assert isinstance(document, dict), "exactly one SecretScanResult object, not a list"
    assert document["scope"] == "full"
    assert isinstance(document["matches"], list)
    assert document["flagged"] is (len(document["matches"]) > 0)
    assert code == (1 if document["flagged"] else 0)