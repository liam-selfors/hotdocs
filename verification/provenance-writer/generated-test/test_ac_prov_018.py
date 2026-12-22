# hotdocs-criterion: sha256:b348a52ed7c072be4e8a891348eb39878d695a6eeb8f5a5e607a7bae11805eb4
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import provenance_writer


EXPECTED_KEYS = [
    "kind",
    "version",
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "characterization",
    "written_at",
]

SOURCE_HASH = "sha256:" + "0123456789abcdef" * 4
WRITTEN_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _criterion_dict(n, result):
    return {
        "id": "AC-FOO-00" + str(n),
        "covers": "R-FOO-00" + str(n),
        "kind": "compiled",
        "result": result,
    }


def _report_dict(results, overall):
    criteria = [_criterion_dict(i + 1, r) for i, r in enumerate(results)]
    return {
        "component_id": "comp-foo",
        "criteria": criteria,
        "requirement_results": {c["covers"]: c["result"] for c in criteria},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _report_object(results, overall):
    d = _report_dict(results, overall)
    criteria = [SimpleNamespace(**c) for c in d["criteria"]]
    fields = dict(d)
    fields["criteria"] = criteria
    return SimpleNamespace(**fields)


def _input_fields(report):
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team", "alice"],
        "source_path": "pipeline/foo/",
        "source_hash": SOURCE_HASH,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": report,
    }


def _dataclass_inputs(report):
    return provenance_writer.SealedProvenanceInputs(**_input_fields(report))


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _run(repo_root, inputs):
    before = _now()
    provenance_writer.write_sealed_provenance("comp-foo", inputs, repo_root)
    after = _now()
    path = repo_root / "pipeline" / "foo" / ".sealed-provenance.json"
    assert path.is_file(), "manifest not written at " + str(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return manifest, before, after


def _all_files(repo_root):
    return sorted(
        p.relative_to(repo_root).as_posix() for p in repo_root.rglob("*") if p.is_file()
    )


def _check_common(manifest, repo_root, before, after):
    assert isinstance(manifest, dict)
    assert list(manifest.keys()) == EXPECTED_KEYS
    assert manifest["kind"] == "sealed-provenance"
    assert manifest["version"] == 1
    assert type(manifest["version"]) is int
    assert manifest["component_id"] == "comp-foo"
    assert manifest["owners"] == ["pipeline-team", "alice"]
    assert manifest["source_path"] == "pipeline/foo/"
    assert manifest["source_hash"] == SOURCE_HASH
    assert manifest["verifier_version"] == "verifier-orchestrator@2.0.0"
    written_at = manifest["written_at"]
    assert isinstance(written_at, str)
    assert WRITTEN_AT_RE.match(written_at), written_at
    ts = datetime.strptime(written_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    assert before <= ts <= after
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()
    assert _all_files(repo_root) == ["pipeline/foo/.sealed-provenance.json"]


def _check_characterization(manifest, overall, passed, total):
    ch = manifest["characterization"]
    assert ch == {"overall": overall, "criteria_passed": passed, "criteria_total": total}
    assert list(ch.keys()) == ["overall", "criteria_passed", "criteria_total"]
    assert type(ch["criteria_passed"]) is int
    assert type(ch["criteria_total"]) is int


def test_all_pass_dataclass_inputs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _dataclass_inputs(_report_dict(["pass", "pass", "pass"], "pass"))
    manifest, before, after = _run(repo_root, inputs)
    _check_common(manifest, repo_root, before, after)
    _check_characterization(manifest, "pass", 3, 3)


def test_one_fail_gives_fail_characterization(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _dataclass_inputs(_report_dict(["pass", "fail", "pass"], "fail"))
    manifest, before, after = _run(repo_root, inputs)
    _check_common(manifest, repo_root, before, after)
    _check_characterization(manifest, "fail", 2, 3)


def test_plain_dict_inputs_and_attribute_criteria_give_same_manifest(tmp_path):
    root_a = tmp_path / "a"
    root_a.mkdir()
    root_b = tmp_path / "b"
    root_b.mkdir()

    manifest_a, before_a, after_a = _run(
        root_a, _dataclass_inputs(_report_dict(["pass", "pass", "pass"], "pass"))
    )
    _check_common(manifest_a, root_a, before_a, after_a)

    dict_inputs = _input_fields(_report_object(["pass", "pass", "pass"], "pass"))
    manifest_b, before_b, after_b = _run(root_b, dict_inputs)
    _check_common(manifest_b, root_b, before_b, after_b)
    _check_characterization(manifest_b, "pass", 3, 3)

    stripped_a = {k: v for k, v in manifest_a.items() if k != "written_at"}
    stripped_b = {k: v for k, v in manifest_b.items() if k != "written_at"}
    assert stripped_a == stripped_b
    assert list(manifest_a.keys()) == list(manifest_b.keys())