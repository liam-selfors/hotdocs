"""One test per AC-PROVCHECK-* criterion in
specs/components/provenance-checker/acceptance/."""

from conftest import write_manifest
from provenance_checker import check_provenance


def _f(obj, name):
    """The corpus's duck-typing convention (D94): a result is a dict or an object."""
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name)


def test_ac_provcheck_002_hash_mismatch_is_a_total_miss(repo_root):
    write_manifest(repo_root, "foo", spec_bundle_hash="H")
    result = check_provenance("comp-foo", "DIFFERENT", {}, repo_root)
    assert _f(result, "hit") is False
    assert _f(result, "verification_report") is None
    assert _f(result, "license_scan") is None
    assert _f(result, "secret_scan") is None


def test_ac_provcheck_003_missing_manifest_is_a_miss(repo_root):
    result = check_provenance("comp-foo", "H", {}, repo_root)
    assert _f(result, "hit") is False


def test_ac_provcheck_004_llm_judge_with_trust_false_is_a_miss(repo_root, monkeypatch):
    write_manifest(repo_root, "foo", spec_bundle_hash="H",
                    verification_report={"criteria": [{"kind": "llm-judge"}]})
    monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", "false")
    result = check_provenance("comp-foo", "H", {}, repo_root)
    assert _f(result, "hit") is False


def test_ac_provcheck_006_read_only_never_touches_the_manifest(repo_root):
    path = write_manifest(repo_root, "foo", spec_bundle_hash="H")
    content_before = path.read_bytes()
    mtime_before = path.stat().st_mtime_ns

    check_provenance("comp-foo", "H", {}, repo_root)  # hit
    check_provenance("comp-foo", "WRONG", {}, repo_root)  # miss

    assert path.read_bytes() == content_before
    assert path.stat().st_mtime_ns == mtime_before
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"  # planted by the fixture (D344)
    assert sorted(repo_root.rglob("*")) == sorted([repo_root / "gen", repo_root / "gen" / "foo", path,
                                                   adapter.parent, adapter])
