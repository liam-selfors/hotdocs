# hotdocs-criterion: sha256:bea3085795196db533ae9760f9fa9a901fec72f600f223c7e6ca7341d9afc1d7
"""CS-COMPLIANCE-001: a licensed-code match blocks the merge, is recorded in the
provenance manifest's license_scan field whatever the outcome, and is surfaced
in the review packet built after the run, also when the run's generation loop
retried a failed attempt first. A later clean run replaces the manifest's
license_scan, and its packet shows the clean result."""

import dataclasses
import hashlib
import json
import re
import subprocess
from pathlib import Path

import component_gate_runner
import license_scanner
import provenance_writer
import review_packet_builder
import secret_scanner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
REFERENCE_ID = "ref-merge-001"

LICENSED_CODE = (
    "def merge_sorted_runs(left_run, right_run):\n"
    "    merged_output = []\n"
    "    left_index = 0\n"
    "    right_index = 0\n"
    "    while left_index < len(left_run) and right_index < len(right_run):\n"
    "        if left_run[left_index] <= right_run[right_index]:\n"
    "            merged_output.append(left_run[left_index])\n"
    "            left_index += 1\n"
    "        else:\n"
    "            merged_output.append(right_run[right_index])\n"
    "            right_index += 1\n"
    "    merged_output.extend(left_run[left_index:])\n"
    "    merged_output.extend(right_run[right_index:])\n"
    "    return merged_output\n"
)

FIRST_TRY_CODE = (
    "def merge_sorted_runs(left_run, right_run):\n"
    "    combined_values = list(left_run) + list(right_run)\n"
    "    return combined_values\n"
)

CLEAN_CODE = (
    "class TemperatureReading:\n"
    "    def __init__(self, celsius_value):\n"
    "        self.celsius_value = celsius_value\n"
    "\n"
    "    def as_fahrenheit(self):\n"
    "        return self.celsius_value * 9 / 5 + 32\n"
    "\n"
    "    def as_kelvin(self):\n"
    "        return self.celsius_value + 273\n"
)

SCAN_KEYS = [
    "component_id",
    "gate_version",
    "evaluated",
    "reason",
    "similarity_score",
    "block_threshold",
    "blocked",
    "matches",
]

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    return dict(vars(value))


def window_hashes(text):
    tokens = [t.lower() for t in TOKEN_RE.findall(text)]
    hashes = set()
    for i in range(len(tokens) - 8):
        window = "\x1f".join(tokens[i:i + 9])
        hashes.add(hashlib.sha256(window.encode("utf-8")).hexdigest())
    return sorted(hashes)


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_fake(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    write_text(repo_root / "gen" / slug / (module_name + ".py"), source)


def read_log(log_path):
    if not log_path.is_file():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


LOG_HELPERS = r'''
import json
from pathlib import Path


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def _field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)
'''


PROVENANCE_CHECKER_BODY = r'''

def _key(component_id):
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64},
    }


def current_sealed_key(component_id, repo_root):
    _log({"dep": "provenance-checker", "call": "current_sealed_key", "component_id": component_id})
    return None


def current_provenance_key(component_id, repo_root):
    _log({"dep": "provenance-checker", "call": "current_provenance_key", "component_id": component_id})
    return _key(component_id)


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log({"dep": "provenance-checker", "call": "check_provenance", "component_id": component_id})
    return {
        "component_id": component_id,
        "hit": False,
        "reason": "no_manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
'''


SPEC_REVIEWER_BODY = r'''

def open_contradictions(component_id, repo_root):
    _log({"dep": "spec-reviewer", "call": "open_contradictions", "component_id": component_id})
    return []
'''


ASSEMBLER_BODY = r'''

def assemble(component_id, repo_root=None, mode="cold"):
    _log({"dep": "spec-bundle-assembler", "call": "assemble", "component_id": component_id, "mode": mode})
    return {
        "component_id": component_id,
        "mode": mode,
        "files": {},
        "spec_bundle_hash": "sha256:" + "0" * 64,
    }
'''


VERIFIER_BODY = r'''

def verify(component_id, repo_root, judge=None, test_author=None):
    _log({"dep": "verifier-orchestrator", "call": "verify", "component_id": component_id})
    return {
        "component_id": component_id,
        "overall": "fail",
        "criteria": [
            {"criterion_id": "AC-WIDGET-001", "covers": ["R-WIDGET-001"], "result": "fail",
             "failure_detail": "stand-in re-verification fails"}
        ],
        "mutation_score": 1.0,
        "assets": [],
        "drivers": [],
    }
'''


CACHE_MANAGER_SOURCE = r'''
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


def get(cache_key, repo_root=None):
    return None


def put(cache_key, cached_result, repo_root=None):
    return None
'''


GENERATION_LOOP_BODY = r'''

PLANS = {
    "licensed": [["first_try", False], ["licensed", True]],
    "clean": [["clean", True]],
}


def make_closures(model, seed, repo_root, llm_backend):
    _log({"dep": "generation-loop", "call": "make_closures"})

    def test_author(bundle):
        return {"model_call_error": None, "file": None}

    def judge(bundle):
        return {"result": "fail", "rationale": "stand-in judge"}

    return test_author, judge


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _report(component_id, passes):
    return {
        "component_id": component_id,
        "overall": "pass" if passes else "fail",
        "criteria": [
            {"criterion_id": "AC-WIDGET-001", "covers": ["R-WIDGET-001"],
             "result": "pass" if passes else "fail",
             "failure_detail": None if passes else "merged order is wrong"}
        ],
        "mutation_score": 1.0,
        "assets": [],
        "drivers": [],
    }


def _generation_result(component_id, file_name, code, spec_bundle_hash, model, mode, feedback):
    return {
        "component_id": component_id,
        "files": {file_name: code},
        "spec_bundle_hash": spec_bundle_hash,
        "model": model,
        "prompt_version": "v1",
        "retry_feedback": list(feedback),
        "generator_version": "generator@3.0.0+v11",
        "mode": mode,
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        "model_call_error": None,
        "refused": False,
    }


def run_attempts(component_id, bundle, repo_root, model, mode="single", max_attempts=3,
                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,
                 on_attempt=None):
    with open(CONTROL, encoding="utf-8") as fh:
        variant = json.load(fh)["variant"]
    _log({"dep": "generation-loop", "call": "run_attempts", "component_id": component_id, "variant": variant})
    slug = _slug(component_id)
    file_name = slug.replace("-", "_") + ".py"
    target = Path(repo_root) / "gen" / slug / file_name
    spec_bundle_hash = _field(bundle, "spec_bundle_hash") or ("sha256:" + "0" * 64)
    feedback = sorted(retry_feedback or [])
    attempts = []
    last_generation = None
    last_report = None
    passed = False
    for number, (code_key, passes) in enumerate(PLANS[variant], start=1):
        if number > max_attempts:
            break
        code = CODE[code_key]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(code, encoding="utf-8")
        generation_result = _generation_result(component_id, file_name, code, spec_bundle_hash, model, mode, feedback)
        verification_report = _report(component_id, passes)
        entry = {
            "number": number,
            "outcome": "passed" if passes else "verification_failed",
            "retry_feedback": list(feedback),
            "error_category": None,
            "failed_requirements": [] if passes else ["R-WIDGET-001"],
            "transcript_sha256": None,
        }
        attempts.append(entry)
        _log({"dep": "generation-loop", "call": "attempt", "number": number, "outcome": entry["outcome"]})
        if on_attempt is not None:
            on_attempt(entry, generation_result, verification_report)
        last_generation = generation_result
        last_report = verification_report
        if passes:
            passed = True
            break
        feedback = sorted(set(feedback) | {"R-WIDGET-001"})
    return {
        "passed": passed,
        "stop_reason": "passed" if passed else "max_attempts",
        "generation_result": last_generation,
        "verification_report": last_report,
        "surface_report": None,
        "attempts": attempts,
    }
'''


TRACKER_BODY = r'''

def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):
    overall = None if verification_report is None else _field(verification_report, "overall")
    _log({"dep": "provenance-tracker", "call": "write_attempt_record",
          "component_id": component_id, "overall": overall})
    return None


def check_readiness(*args, **kwargs):
    gen_dir = Path(REPO_ROOT) / "gen"
    components = {}
    served = {}
    for child in sorted(gen_dir.iterdir()):
        manifest_path = child / ".provenance.json"
        if not child.is_dir() or not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        component_id = "comp-" + child.name
        license_scan = manifest.get("license_scan")
        components[component_id] = {
            "component_id": component_id,
            "ready": not bool((license_scan or {}).get("blocked")),
            "provenance_hit": manifest.get("provenance_hit"),
            "verification_report": manifest.get("verification_report"),
            "license_scan": license_scan,
            "secret_scan": manifest.get("secret_scan"),
        }
        served[component_id] = license_scan
    _log({"dep": "provenance-tracker", "call": "check_readiness", "served": served})
    return {
        "ready": all(entry["ready"] for entry in components.values()),
        "components": components,
        "capabilities": {},
    }
'''


def build_fixture(repo_root, log_path, control_path):
    # Spec corpus for the one generated component. It is not sealed: the
    # criterion is about a generated candidate going through the pipeline.
    comp = repo_root / "specs" / "components" / SLUG
    write_text(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "Merges two sorted runs into one sorted list.\n",
    )
    write_text(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\nThe widget MUST merge two sorted runs into one sorted list.\n",
    )
    write_text(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given two sorted runs\n"
        "When they are merged\n"
        "Then the output is one sorted list\n"
        "```\n",
    )
    write_text(
        comp / "interface" / "library.md",
        "# Library\n\n```\nmerge_sorted_runs(left_run: list, right_run: list) -> list\n```\n",
    )
    write_text(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write_text(repo_root / "specs" / "glossary.md", "# Glossary\n\nNo terms.\n")
    (repo_root / "verification" / SLUG).mkdir(parents=True, exist_ok=True)

    header = "LOG = " + repr(str(log_path)) + "\n"
    write_fake(repo_root, "provenance-checker", header + LOG_HELPERS + PROVENANCE_CHECKER_BODY)
    write_fake(repo_root, "spec-reviewer", header + LOG_HELPERS + SPEC_REVIEWER_BODY)
    write_fake(repo_root, "spec-bundle-assembler", header + LOG_HELPERS + ASSEMBLER_BODY)
    write_fake(repo_root, "verifier-orchestrator", header + LOG_HELPERS + VERIFIER_BODY)
    write_fake(repo_root, "cache-manager", CACHE_MANAGER_SOURCE)
    code_table = {"first_try": FIRST_TRY_CODE, "licensed": LICENSED_CODE, "clean": CLEAN_CODE}
    write_fake(
        repo_root,
        "generation-loop",
        header
        + "CONTROL = " + repr(str(control_path)) + "\n"
        + "CODE = " + repr(code_table) + "\n"
        + LOG_HELPERS
        + GENERATION_LOOP_BODY,
    )
    write_fake(
        repo_root,
        "provenance-tracker",
        header + "REPO_ROOT = " + repr(str(repo_root)) + "\n" + LOG_HELPERS + TRACKER_BODY,
    )

    # The reference corpus lives outside the scanned trees.
    corpus_path = repo_root / "compliance" / "license-corpus.json"
    corpus = {
        "corpus_version": 3,
        "block_threshold": 0.70,
        "entries": [
            {
                "reference_id": REFERENCE_ID,
                "license_family": "GPL",
                "risk_tier": "high",
                "hashes": window_hashes(LICENSED_CODE),
            }
        ],
    }
    write_text(corpus_path, json.dumps(corpus, indent=2) + "\n")
    return corpus_path


def init_git(repo_root):
    commands = [
        ["git", "-c", "init.defaultBranch=main", "init"],
        ["git", "add", "-A"],
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "fixture"],
    ]
    for command in commands:
        try:
            subprocess.run(command, cwd=str(repo_root), capture_output=True, check=False)
        except OSError:
            return


def read_manifest_scan(repo_root, top):
    path = repo_root / top / SLUG / ".provenance.json"
    assert path.is_file(), "no provenance manifest at " + str(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert "license_scan" in manifest
    return manifest


def packet_license_entries(packet):
    compliance = field(packet, "compliance_flags")
    entries = field(compliance, "license_scan")
    found = []
    for entry in entries:
        if field(entry, "component_id") == COMPONENT_ID:
            found.append(as_plain(field(entry, "result")))
    return found


def run_pipeline(repo_root, control_path, variant):
    control_path.write_text(json.dumps({"variant": variant}), encoding="utf-8")
    return component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "anthropic:claude-sonnet-5"
    )


def test_cs_compliance_001(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    control_path = tmp_path / "control.json"
    corpus_path = build_fixture(repo_root, log_path, control_path)

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(repo_root)
    init_git(repo_root)

    corpus_digest = hashlib.sha256(corpus_path.read_bytes()).hexdigest()[:12]
    expected_gate_version = "license_scanner@4.0.3+" + corpus_digest
    assert license_scanner.gate_version(repo_root) == expected_gate_version

    # ---- Run 1: attempt 1 fails verification, attempt 2 is licensed code ----
    result = run_pipeline(repo_root, control_path, "licensed")

    calls = read_log(log_path)
    attempts_logged = [c for c in calls if c.get("call") == "attempt"]
    assert [c["outcome"] for c in attempts_logged] == ["verification_failed", "passed"]
    records = [c for c in calls if c.get("call") == "write_attempt_record"]
    assert [r["overall"] for r in records] == ["fail", "pass"]

    scan = as_plain(field(result, "license_scan"))
    assert scan["evaluated"] is True
    assert scan["gate_version"] == expected_gate_version
    assert scan["similarity_score"] >= scan["block_threshold"]
    assert scan["blocked"] is True, "a licensed-code match must block the merge"
    assert any(m["reference_id"] == REFERENCE_ID for m in scan["matches"])

    for top in ("gen", "verification"):
        manifest = read_manifest_scan(repo_root, top)
        recorded = manifest["license_scan"]
        for key in SCAN_KEYS:
            assert recorded[key] == scan[key], (top, key)
        assert recorded["blocked"] is True
        assert manifest["attempts"] == 2
        assert len(manifest["attempt_history"]) == 2

    log_size = len(read_log(log_path))
    packet = review_packet_builder.build_review_packet([COMPONENT_ID, "R-WIDGET-001"], repo_root)
    readiness = [c for c in read_log(log_path)[log_size:] if c.get("call") == "check_readiness"]
    assert readiness, "the review packet must read flags through provenance-tracker's check_readiness"
    assert readiness[-1]["served"][COMPONENT_ID]["blocked"] is True

    flagged = packet_license_entries(packet)
    assert flagged, "the blocked license finding must appear in the review packet"
    assert any(r["blocked"] is True for r in flagged)
    for r in flagged:
        assert r["similarity_score"] == scan["similarity_score"]
        assert r["gate_version"] == scan["gate_version"]

    # ---- Run 2: a later, separate run whose scan is clean ----
    result2 = run_pipeline(repo_root, control_path, "clean")

    scan2 = as_plain(field(result2, "license_scan"))
    assert scan2["evaluated"] is True
    assert scan2["blocked"] is False
    assert scan2["similarity_score"] < scan2["block_threshold"]

    for top in ("gen", "verification"):
        manifest2 = read_manifest_scan(repo_root, top)
        recorded2 = manifest2["license_scan"]
        for key in SCAN_KEYS:
            assert recorded2[key] == scan2[key], (top, key)
        assert recorded2["blocked"] is False

    log_size = len(read_log(log_path))
    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID, "R-WIDGET-001"], repo_root)
    readiness2 = [c for c in read_log(log_path)[log_size:] if c.get("call") == "check_readiness"]
    assert readiness2
    assert readiness2[-1]["served"][COMPONENT_ID]["blocked"] is False

    shown = packet_license_entries(packet2)
    assert not any(r["blocked"] is True for r in shown), "the stale blocked finding must not survive a clean run"
    for r in shown:
        assert r["similarity_score"] == scan2["similarity_score"]
        assert r["blocked"] is False