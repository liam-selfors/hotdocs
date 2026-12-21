# hotdocs-criterion: sha256:8e8d94de9e7eaa988790100e129795914e271e08afcfbfeb9d6230f5ee2e8f79
"""CS-COMPLIANCE-001: licensed-code similarity blocks the merge, is recorded in
the provenance manifest's license_scan whatever the outcome, and surfaces in the
review packet built afterwards (via provenance-tracker's check_readiness),
including when the generation loop retried a verification failure first. A later
clean run replaces the manifest's license_scan and its packet shows that result.
"""

import hashlib
import json
import re
from pathlib import Path

import component_gate_runner
import license_scanner
import provenance_writer  # noqa: F401  (real writer is loaded by the gate runner)
import review_packet_builder
import secret_scanner  # noqa: F401  (real scanner is loaded by the gate runner)


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODULE_NAME = "widget"
MODEL = "anthropic:claude-sonnet-5"


LICENSED_CODE = (
    "def interleave_ledger_rows(left_rows, right_rows, merge_key):\n"
    "    merged_output = []\n"
    "    left_index = 0\n"
    "    right_index = 0\n"
    "    while left_index < len(left_rows) and right_index < len(right_rows):\n"
    "        if merge_key(left_rows[left_index]) <= merge_key(right_rows[right_index]):\n"
    "            merged_output.append(left_rows[left_index])\n"
    "            left_index = left_index + 1\n"
    "        else:\n"
    "            merged_output.append(right_rows[right_index])\n"
    "            right_index = right_index + 1\n"
    "    merged_output.extend(left_rows[left_index:])\n"
    "    merged_output.extend(right_rows[right_index:])\n"
    "    return merged_output\n"
)

DRAFT_CODE = (
    "def interleave_draft(values):\n"
    "    return values\n"
)

CLEAN_CODE = (
    "def widget_area(width_value, height_value):\n"
    "    product = width_value * height_value\n"
    "    return product\n"
    "\n"
    "\n"
    "def widget_label(count_value):\n"
    "    total = count_value + 7\n"
    "    return total\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def window_hashes(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'""".*?"""', " ", text, flags=re.S)
    text = re.sub(r"'''.*?'''", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"#[^\n]*", " ", text)
    tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", text)]
    hashes = set()
    for i in range(len(tokens) - 8):
        window = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(hashes)


# ---------------------------------------------------------------- fake sources

COMMON_HEADER = r'''
import json
from pathlib import Path


def _root():
    return Path(__file__).resolve().parents[2]


def _log(entry):
    log_path = _root() / "logs" / "calls.log"
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def _scenario():
    return json.loads((_root() / "fixture" / "scenario.json").read_text(encoding="utf-8"))
'''

CACHE_MANAGER_SRC = COMMON_HEADER + r'''

class CacheKey:
    def __init__(self, spec_bundle_hash=None, gate_inputs_hash=None, gate_version=None, model_pin=None):
        self.spec_bundle_hash = spec_bundle_hash
        self.gate_inputs_hash = gate_inputs_hash
        self.gate_version = gate_version
        self.model_pin = model_pin


class CachedResult:
    def __init__(self, gate_type=None, payload=None, stored_at=None):
        self.gate_type = gate_type
        self.payload = payload
        self.stored_at = stored_at


class Miss:
    def __init__(self, reason="stand-in-always-misses"):
        self.reason = reason
        self.payload = None


def get(cache_key, repo_root=None):
    _log({"call": "cache_get"})
    return Miss()


def put(cache_key, cached_result, repo_root=None):
    _log({"call": "cache_put", "gate_type": getattr(cached_result, "gate_type", None)})
    return None
'''

PROVENANCE_CHECKER_SRC = COMMON_HEADER + r'''

ZERO_HASH = "sha256:" + "0" * 64


def current_sealed_key(component_id, repo_root):
    _log({"call": "current_sealed_key", "component_id": component_id})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"call": "current_provenance_key", "component_id": component_id})
    return {
        "component_id": component_id,
        "spec_bundle_hash": ZERO_HASH,
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": {"spec": ZERO_HASH, "dependency_code": ZERO_HASH},
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    reason = _scenario()["provenance_reason"]
    _log({"call": "check_provenance", "component_id": component_id, "reason": reason})
    return {
        "component_id": component_id,
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
'''

SPEC_REVIEWER_SRC = COMMON_HEADER + r'''

def open_contradictions(component_id, repo_root):
    _log({"call": "open_contradictions", "component_id": component_id})
    return []
'''

SPEC_BUNDLE_ASSEMBLER_SRC = COMMON_HEADER + r'''

def assemble(component_id, repo_root=None, mode="cold"):
    _log({"call": "assemble", "component_id": component_id, "mode": mode})
    return {
        "component_id": component_id,
        "mode": mode,
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "files": {},
    }
'''

GENERATION_LOOP_SRC = COMMON_HEADER + r'''

def make_closures(model, seed, repo_root, llm_backend):
    _log({"call": "make_closures"})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "pass", "rationale": "stand-in"}

    return test_author, judge


def _get(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def run_attempts(component_id, bundle, repo_root, model, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None,
                 allow_unisolated_exec=False, on_attempt=None):
    scenario = _scenario()
    slug = component_id[len("comp-"):]
    module_name = slug.replace("-", "_")
    requirement_id = "R-" + slug.upper() + "-001"
    criterion_id = "AC-" + slug.upper() + "-001"
    bundle_hash = _get(bundle, "spec_bundle_hash")
    feedback = sorted(retry_feedback or [])
    attempts = []
    generation_result = None
    verification_report = None
    passed = False
    for number, plan in enumerate(scenario["attempts"][:max_attempts], start=1):
        target = Path(repo_root) / "gen" / slug / (module_name + ".py")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(plan["code"], encoding="utf-8")
        ok = plan["verify"] == "pass"
        generation_result = {
            "component_id": component_id,
            "files": {module_name + ".py": plan["code"]},
            "spec_bundle_hash": bundle_hash,
            "model": model,
            "prompt_version": "v1",
            "retry_feedback": list(feedback),
            "mode": mode,
            "generator_version": "generator@3.0.0+stand-in",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
            "model_call_error": None,
            "refused": False,
        }
        verification_report = {
            "component_id": component_id,
            "overall": "pass" if ok else "fail",
            "criteria": [{
                "criterion_id": criterion_id,
                "covers": [requirement_id],
                "result": "pass" if ok else "fail",
            }],
            "assets": [],
            "drivers": [],
        }
        failed = [] if ok else [requirement_id]
        attempt = {
            "number": number,
            "outcome": "passed" if ok else "verification_failed",
            "retry_feedback": list(feedback),
            "error_category": None,
            "failed_requirements": failed,
            "transcript_sha256": None,
        }
        attempts.append(attempt)
        _log({"call": "attempt_made", "number": number, "outcome": attempt["outcome"]})
        if on_attempt is not None:
            on_attempt(attempt, generation_result, verification_report)
            _log({"call": "on_attempt_returned", "number": number})
        if ok:
            passed = True
            break
        feedback = sorted(set(feedback) | set(failed))
    return {
        "component_id": component_id,
        "passed": passed,
        "stop_reason": "passed" if passed else "max_attempts",
        "generation_result": generation_result,
        "verification_report": verification_report,
        "surface_report": None,
        "attempts": attempts,
    }
'''

PROVENANCE_TRACKER_SRC = COMMON_HEADER + r'''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    overall = None
    if verification_report is not None:
        overall = (verification_report["overall"] if isinstance(verification_report, dict)
                   else getattr(verification_report, "overall"))
    _log({
        "call": "write_attempt_record",
        "component_id": component_id,
        "has_report": verification_report is not None,
        "overall": overall,
        "spec_bundle_hash": spec_bundle_hash,
    })
    return None


def check_readiness(*args, **kwargs):
    root = _root()
    components = {}
    blocked_ids = []
    comp_root = root / "specs" / "components"
    for comp_dir in sorted(p for p in comp_root.iterdir() if p.is_dir()):
        cid = "comp-" + comp_dir.name
        manifest_path = root / "gen" / comp_dir.name / ".provenance.json"
        manifest = None
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        license_scan = manifest.get("license_scan") if manifest else None
        secret_scan = manifest.get("secret_scan") if manifest else None
        verification_report = manifest.get("verification_report") if manifest else None
        is_blocked = bool(license_scan and license_scan.get("blocked")) or bool(
            secret_scan and secret_scan.get("flagged"))
        if is_blocked:
            blocked_ids.append(cid)
        components[cid] = {
            "component_id": cid,
            "ready": manifest is not None and not is_blocked,
            "has_manifest": manifest is not None,
            "provenance_hit": bool(manifest.get("provenance_hit")) if manifest else False,
            "verification_report": verification_report,
            "license_scan": license_scan,
            "secret_scan": secret_scan,
            "reasons": [],
        }
    _log({
        "call": "check_readiness",
        "license_blocked": {
            k: bool(v["license_scan"] and v["license_scan"].get("blocked"))
            for k, v in components.items()
        },
    })
    return {
        "ready": not blocked_ids and all(v["ready"] for v in components.values()),
        "components": components,
        "capabilities": {},
    }
'''


def write_fake(root, slug, source):
    module_name = slug.replace("-", "_")
    path = root / "gen" / slug / (module_name + ".py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    return path


def build_fixture(root):
    (root / "logs").mkdir(parents=True, exist_ok=True)
    (root / "logs" / "calls.log").write_text("", encoding="utf-8")
    (root / "fixture").mkdir(parents=True, exist_ok=True)

    comp = root / "specs" / "components" / SLUG
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "interface").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/widget/\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Merges ledger rows.\n",
        encoding="utf-8",
    )
    (comp / "requirements" / "R-WIDGET-001.md").write_text(
        "# R-WIDGET-001\n\nThe widget merges two sorted ledgers into one.\n",
        encoding="utf-8",
    )
    (comp / "acceptance" / "AC-WIDGET-001.md").write_text(
        "# AC-WIDGET-001\n\nCovers: R-WIDGET-001\n\n"
        "Given two sorted ledgers, when merged, then the output is sorted.\n",
        encoding="utf-8",
    )

    write_fake(root, "cache-manager", CACHE_MANAGER_SRC)
    write_fake(root, "provenance-checker", PROVENANCE_CHECKER_SRC)
    write_fake(root, "spec-reviewer", SPEC_REVIEWER_SRC)
    write_fake(root, "spec-bundle-assembler", SPEC_BUNDLE_ASSEMBLER_SRC)
    write_fake(root, "generation-loop", GENERATION_LOOP_SRC)
    write_fake(root, "provenance-tracker", PROVENANCE_TRACKER_SRC)

    corpus = {
        "corpus_version": 3,
        "block_threshold": 0.70,
        "entries": [{
            "reference_id": "ref-ledger-merge",
            "license_family": "gpl-3.0",
            "risk_tier": "high",
            "hashes": window_hashes(LICENSED_CODE),
        }],
    }
    corpus_path = root / "corpus" / "licensed.json"
    corpus_path.parent.mkdir(parents=True, exist_ok=True)
    corpus_path.write_text(json.dumps(corpus, indent=2), encoding="utf-8")
    return corpus_path


def write_scenario(root, scenario):
    (root / "fixture" / "scenario.json").write_text(json.dumps(scenario), encoding="utf-8")


def read_log(root):
    lines = (root / "logs" / "calls.log").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def reset_log(root):
    (root / "logs" / "calls.log").write_text("", encoding="utf-8")


def read_manifests(root):
    manifests = []
    for base in ("gen", "verification"):
        path = root / base / SLUG / ".provenance.json"
        if base == "gen":
            assert path.is_file(), "provenance manifest missing at " + str(path)
        if path.is_file():
            manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def license_cli_exit(root, capsys):
    try:
        code = license_scanner.main([COMPONENT_ID, "--repo-root", str(root), "--format=json"])
    except SystemExit as exc:
        code = exc.code
    capsys.readouterr()
    return code


def packet_license_entries(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


def test_cs_compliance_001_licensed_code_blocks_records_and_surfaces(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    corpus_path = build_fixture(root)

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(root)

    # ---------------------------------------------------------- run 1: blocked
    write_scenario(root, {
        "provenance_reason": "no-manifest",
        "attempts": [
            {"code": DRAFT_CODE, "verify": "fail"},
            {"code": LICENSED_CODE, "verify": "pass"},
        ],
    })

    result = component_gate_runner.run_component_gates(COMPONENT_ID, root, MODEL, max_attempts=3)

    # The loop retried: attempt 1 failed verification, attempt 2 is the scanned candidate.
    attempts = field(result, "attempts")
    assert [field(a, "outcome") for a in attempts] == ["verification_failed", "passed"]
    log = read_log(root)
    assert [e["number"] for e in log if e["call"] == "on_attempt_returned"] == [1, 2]
    records = [e for e in log if e["call"] == "write_attempt_record"]
    assert [r["overall"] for r in records] == ["fail", "pass"]

    lic = field(result, "license_scan")
    assert field(lic, "evaluated") is True
    assert field(lic, "blocked") is True
    assert field(lic, "similarity_score") >= field(lic, "block_threshold")
    assert "ref-ledger-merge" in [field(m, "reference_id") for m in field(lic, "matches")]

    # The merge is blocked: the license gate reports blocked (exit 1).
    assert license_cli_exit(root, capsys) == 1

    # Recorded into the provenance manifest's license_scan field.
    manifests = read_manifests(root)
    for manifest in manifests:
        recorded = manifest["license_scan"]
        assert recorded["blocked"] is True
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == field(lic, "similarity_score")
        assert recorded["gate_version"] == field(lic, "gate_version")
        assert "ref-ledger-merge" in [m["reference_id"] for m in recorded["matches"]]
        assert [h["outcome"] for h in manifest["attempt_history"]] == ["verification_failed", "passed"]
        assert manifest["attempts"] == 2
    blocked_score = manifests[0]["license_scan"]["similarity_score"]

    # The review packet built after the run shows the finding, read via check_readiness.
    reset_log(root)
    packet = review_packet_builder.build_review_packet([COMPONENT_ID], root)
    assert any(e["call"] == "check_readiness" for e in read_log(root))
    entries = packet_license_entries(packet)
    assert entries, "license finding missing from review packet"
    assert any(
        field(field(e, "result"), "blocked") is True
        and field(field(e, "result"), "similarity_score") == blocked_score
        for e in entries
    )

    # ---------------------------------------------------- run 2: separate, clean
    reset_log(root)
    write_scenario(root, {
        "provenance_reason": "spec-changed",
        "attempts": [{"code": CLEAN_CODE, "verify": "pass"}],
    })

    result2 = component_gate_runner.run_component_gates(COMPONENT_ID, root, MODEL, max_attempts=3)
    lic2 = field(result2, "license_scan")
    assert field(lic2, "evaluated") is True
    assert field(lic2, "blocked") is False
    assert field(lic2, "similarity_score") < field(lic2, "block_threshold")

    assert license_cli_exit(root, capsys) == 0

    manifests2 = read_manifests(root)
    for manifest in manifests2:
        recorded = manifest["license_scan"]
        assert recorded["blocked"] is False
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == field(lic2, "similarity_score")
        assert recorded["similarity_score"] != blocked_score
        assert [h["outcome"] for h in manifest["attempt_history"]] == ["passed"]
    clean_score = manifests2[0]["license_scan"]["similarity_score"]

    reset_log(root)
    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], root)
    assert any(e["call"] == "check_readiness" for e in read_log(root))
    entries2 = packet_license_entries(packet2)
    for e in entries2:
        res = field(e, "result")
        assert field(res, "blocked") is False
        assert field(res, "similarity_score") == clean_score
    assert not any(field(field(e, "result"), "blocked") is True for e in entries2)