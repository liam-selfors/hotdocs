# hotdocs-criterion: sha256:382a270dc63bbf69c9812b73736485e77943351f0dd40c5f97a68262564b7a9e
"""CS-COMPLIANCE-001: a licensed-code match is blocked, recorded in the
provenance manifest's license_scan whatever the outcome, and surfaced in the
review packet built after the run, also after a retried attempt; a later
clean run replaces the recorded result and its packet shows the clean one."""

import dataclasses
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
SPEC_BUNDLE_HASH = "sha256:" + "0" * 64


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_dict(value):
    if value is None or isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    return dict(vars(value))


# Licensed code: no comments, no string literals, so window hashing is exact.
LICENSED_CODE = (
    "def compute_checksum_table(values, modulus):\n"
    "    table = []\n"
    "    accumulator = 0\n"
    "    for index, value in enumerate(values):\n"
    "        accumulator = (accumulator * 31 + value) % modulus\n"
    "        table.append(accumulator ^ index)\n"
    "    return table\n"
    "\n"
    "\n"
    "def merge_sorted_runs(left, right):\n"
    "    merged = []\n"
    "    i = 0\n"
    "    j = 0\n"
    "    while i < len(left) and j < len(right):\n"
    "        if left[i] <= right[j]:\n"
    "            merged.append(left[i])\n"
    "            i += 1\n"
    "        else:\n"
    "            merged.append(right[j])\n"
    "            j += 1\n"
    "    merged.extend(left[i:])\n"
    "    merged.extend(right[j:])\n"
    "    return merged\n"
)

FIRST_ATTEMPT_CODE = (
    "def compute_checksum_table(values, modulus):\n"
    "    return []\n"
)

CLEAN_CODE = (
    "def add_numbers(first_number, second_number):\n"
    "    total_value = first_number + second_number\n"
    "    return total_value\n"
    "\n"
    "\n"
    "def scale_number(base_number, factor_number):\n"
    "    scaled_value = base_number * factor_number\n"
    "    return scaled_value\n"
)


def _window_hashes(text):
    s = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    s = re.sub(r'""".*?"""', " ", s, flags=re.S)
    s = re.sub(r"'''.*?'''", " ", s, flags=re.S)
    s = re.sub(r"//[^\n]*", " ", s)
    s = re.sub(r"#[^\n]*", " ", s)
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", s)]
    hashes = set()
    for i in range(len(tokens) - 8):
        window = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(hashes)


LOG_HELPER = r'''
def _log(line):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
'''

PROVENANCE_CHECKER_BODY = r'''

def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key " + component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key " + component_id)
    return {
        "component_id": component_id,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": {
            "spec": "sha256:" + "1" * 64,
            "dependency_code": "sha256:" + "2" * 64,
        },
        "indirect_code": {},
        "testing_hash": None,
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance " + component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "code_changes": [],
        "notes": [],
    }


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance " + component_id)
    return {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "code_changes": [],
        "notes": [],
    }
'''

SPEC_REVIEWER_BODY = r'''

def open_contradictions(component_id, repo_root):
    _log("open_contradictions " + component_id)
    return []
'''

SPEC_BUNDLE_ASSEMBLER_BODY = r'''

def assemble(component_id, repo_root=None, mode="cold"):
    _log("assemble " + component_id + " " + str(mode))
    return {
        "component_id": component_id,
        "mode": mode,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "files": {},
    }


def criterion_headers(component_id, repo_root):
    _log("criterion_headers " + component_id)
    return []
'''

GENERATION_LOOP_BODY = r'''
import json
from pathlib import Path


def make_closures(model, seed, repo_root, llm_backend):
    _log("make_closures")

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": "stand-in"}

    return test_author, judge


def _generation_result(component_id, rel, code, model, mode, feedback):
    return {
        "component_id": component_id,
        "files": {rel: code},
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": model,
        "prompt_version": "v1",
        "retry_feedback": list(feedback) if feedback else None,
        "model_call_error": None,
        "refused": False,
        "mode": mode,
        "generator_version": "generator@3.0.0+v11",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _report(component_id, criterion_id, requirement_id, failed):
    result = "fail" if failed else "pass"
    return {
        "component_id": component_id,
        "overall": result,
        "criteria": [
            {
                "criterion_id": criterion_id,
                "covers": [requirement_id],
                "result": result,
                "failure_origin": "code" if failed else None,
            }
        ],
        "mutation_score": 1.0,
        "assets": [],
        "drivers": [],
        "screenshots": [],
    }


def run_attempts(component_id, bundle, repo_root, model, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    _log("run_attempts " + component_id)
    control = json.loads(Path(CONTROL_PATH).read_text(encoding="utf-8"))
    slug = component_id[len("comp-"):]
    rel = "gen/" + slug + "/" + slug.replace("-", "_") + ".py"
    requirement_id = "R-" + slug.upper() + "-001"
    criterion_id = "AC-" + slug.upper() + "-001"
    target = Path(repo_root) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    plan = []
    if control["retry_first"]:
        plan.append(("verification_failed", control["first_code"]))
    plan.append(("passed", control["final_code"]))
    attempts = []
    feedback = sorted(retry_feedback or [])
    gen = None
    report = None
    for number, (outcome, code) in enumerate(plan, start=1):
        target.write_text(code, encoding="utf-8")
        gen = _generation_result(component_id, rel, code, model, mode, feedback)
        failed = [requirement_id] if outcome == "verification_failed" else []
        report = _report(component_id, criterion_id, requirement_id, bool(failed))
        attempt = {
            "number": number,
            "outcome": outcome,
            "retry_feedback": list(feedback),
            "error_category": None,
            "failed_requirements": failed,
            "transcript_sha256": None,
        }
        attempts.append(attempt)
        on_attempt(attempt, gen, report)
        _log("on_attempt " + str(number) + " " + outcome)
        feedback = sorted(set(feedback) | set(failed))
    return {
        "component_id": component_id,
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": report,
        "surface_report": None,
    }
'''

PROVENANCE_TRACKER_BODY = r'''
import json
from pathlib import Path


def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    if verification_report is None:
        overall = "none"
    elif isinstance(verification_report, dict):
        overall = str(verification_report.get("overall"))
    else:
        overall = str(getattr(verification_report, "overall", None))
    _log("write_attempt_record " + component_id + " " + overall)
    return None


def check_readiness(*args, **kwargs):
    _log("check_readiness")
    root = Path(REPO_ROOT)
    components = {}
    all_ready = True
    for component_id in COMPONENT_IDS:
        slug = component_id[len("comp-"):]
        manifest_path = root / "gen" / slug / ".provenance.json"
        manifest = {}
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        report = manifest.get("verification_report")
        license_scan = manifest.get("license_scan")
        secret_scan = manifest.get("secret_scan")
        ready = (
            isinstance(report, dict) and report.get("overall") == "pass"
            and not (isinstance(license_scan, dict) and license_scan.get("blocked"))
            and not (isinstance(secret_scan, dict) and secret_scan.get("flagged"))
        )
        all_ready = all_ready and ready
        components[component_id] = {
            "component_id": component_id,
            "ready": ready,
            "provenance_hit": manifest.get("provenance_hit", False),
            "verification_report": report,
            "license_scan": license_scan,
            "secret_scan": secret_scan,
            "reasons": [],
        }
    return {"ready": all_ready, "components": components, "capabilities": {}}
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_spec_corpus(repo):
    comp = repo / "specs" / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Generated helper functions for the compliance gate fixture.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\nThe widget MUST provide a checksum table helper.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a list of values\n"
        "When the checksum table is computed\n"
        "Then one entry is produced per value\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ncompute_checksum_table(values: list[int], modulus: int) -> list[int]\n```\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    _write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Widget** - the fixture component.\n")


def _write_fakes(repo, log_path, control_path):
    header = "LOG_PATH = " + repr(str(log_path)) + "\n"
    header += "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
    header += "CONTROL_PATH = " + repr(str(control_path)) + "\n"
    header += "REPO_ROOT = " + repr(str(repo)) + "\n"
    header += "COMPONENT_IDS = " + repr([COMPONENT_ID]) + "\n"
    fakes = {
        "provenance-checker": PROVENANCE_CHECKER_BODY,
        "spec-reviewer": SPEC_REVIEWER_BODY,
        "spec-bundle-assembler": SPEC_BUNDLE_ASSEMBLER_BODY,
        "generation-loop": GENERATION_LOOP_BODY,
        "provenance-tracker": PROVENANCE_TRACKER_BODY,
    }
    for slug, body in fakes.items():
        module_name = slug.replace("-", "_")
        _write(repo / "gen" / slug / (module_name + ".py"), header + LOG_HELPER + body)


def _git_init(repo):
    try:
        subprocess.run(["git", "init", "-q"], cwd=repo, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "add", "-A"], cwd=repo, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                        "commit", "-q", "-m", "fixture"], cwd=repo, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (FileNotFoundError, OSError):
        pass


def _log_lines(log_path):
    if not log_path.is_file():
        return []
    return log_path.read_text(encoding="utf-8").splitlines()


def _read_manifest(repo, top):
    path = repo / top / SLUG / ".provenance.json"
    assert path.is_file(), "no manifest at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def _packet_license_entries(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    assert isinstance(entries, list)
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


@pytest.mark.parametrize("retry_first", [True, False], ids=["after-retry", "first-attempt"])
def test_cs_compliance_001_license_flag_blocked_recorded_and_in_packet(tmp_path, monkeypatch, retry_first):
    repo = tmp_path / "repo"
    repo.mkdir()
    log_path = tmp_path / "calls.log"
    control_path = tmp_path / "control.json"
    corpus_path = tmp_path / "corpus.json"

    _write_spec_corpus(repo)
    _write_fakes(repo, log_path, control_path)

    corpus = {
        "corpus_version": 3,
        "block_threshold": 0.70,
        "entries": [
            {
                "reference_id": "ref-licensed-001",
                "license_family": "gpl-3.0",
                "risk_tier": "high",
                "hashes": _window_hashes(LICENSED_CODE),
            }
        ],
    }
    assert corpus["entries"][0]["hashes"]
    corpus_path.write_text(json.dumps(corpus), encoding="utf-8")
    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(repo)
    _git_init(repo)

    # ---- Run 1: the candidate matches licensed code above the threshold.
    control_path.write_text(json.dumps({
        "retry_first": retry_first,
        "first_code": FIRST_ATTEMPT_CODE,
        "final_code": LICENSED_CODE,
    }), encoding="utf-8")

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo, "stand-in-model")

    lines = _log_lines(log_path)
    expected_attempts = 2 if retry_first else 1
    assert any(l.startswith("run_attempts ") for l in lines), "gate runner did not generate"
    assert len([l for l in lines if l.startswith("write_attempt_record ")]) == expected_attempts
    if retry_first:
        assert "write_attempt_record " + COMPONENT_ID + " fail" in lines
    assert field(result, "provenance_hit") is False
    assert field(result, "miss_reason") == "no manifest"
    assert len(field(result, "attempts")) == expected_attempts

    scan = field(result, "license_scan")
    assert scan is not None
    assert field(scan, "evaluated") is True
    assert field(scan, "blocked") is True, "licensed-code match did not block the merge"
    assert field(scan, "similarity_score") >= field(scan, "block_threshold")

    for top in ("gen", "verification"):
        manifest = _read_manifest(repo, top)
        recorded = manifest["license_scan"]
        assert isinstance(recorded, dict)
        assert recorded["blocked"] is True
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == field(scan, "similarity_score")
        assert recorded["gate_version"] == field(scan, "gate_version")
        assert manifest["attempts"] == expected_attempts
        history = manifest["attempt_history"]
        assert [h["number"] for h in history] == list(range(1, expected_attempts + 1))
        if retry_first:
            assert history[0]["outcome"] == "verification_failed"

    readiness_before = len([l for l in _log_lines(log_path) if l == "check_readiness"])
    packet = review_packet_builder.build_review_packet([COMPONENT_ID, "R-WIDGET-001"], repo)
    readiness_after = len([l for l in _log_lines(log_path) if l == "check_readiness"])
    assert readiness_after > readiness_before, "packet did not read the stand-in provenance-tracker"

    manifest = _read_manifest(repo, "gen")
    entries = _packet_license_entries(packet)
    assert entries, "license finding missing from the review packet"
    blocked_entries = [e for e in entries if field(field(e, "result"), "blocked") is True]
    assert blocked_entries, "packet does not show the blocked license scan"
    shown = field(blocked_entries[0], "result")
    assert field(shown, "similarity_score") == manifest["license_scan"]["similarity_score"]

    # ---- Run 2: a later, separate run whose scan is clean.
    control_path.write_text(json.dumps({
        "retry_first": False,
        "first_code": FIRST_ATTEMPT_CODE,
        "final_code": CLEAN_CODE,
    }), encoding="utf-8")

    result2 = component_gate_runner.run_component_gates(COMPONENT_ID, repo, "stand-in-model")
    scan2 = field(result2, "license_scan")
    assert field(scan2, "evaluated") is True
    assert field(scan2, "blocked") is False

    for top in ("gen", "verification"):
        manifest2 = _read_manifest(repo, top)
        recorded2 = manifest2["license_scan"]
        assert recorded2["blocked"] is False
        assert recorded2["evaluated"] is True
        assert recorded2["similarity_score"] == field(scan2, "similarity_score")
        assert recorded2["similarity_score"] < recorded2["block_threshold"]

    readiness_before = len([l for l in _log_lines(log_path) if l == "check_readiness"])
    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID, "R-WIDGET-001"], repo)
    readiness_after = len([l for l in _log_lines(log_path) if l == "check_readiness"])
    assert readiness_after > readiness_before

    manifest2 = _read_manifest(repo, "gen")
    entries2 = _packet_license_entries(packet2)
    for entry in entries2:
        shown2 = field(entry, "result")
        assert field(shown2, "blocked") is False, "packet still shows the earlier blocked scan"
        assert field(shown2, "similarity_score") == manifest2["license_scan"]["similarity_score"]