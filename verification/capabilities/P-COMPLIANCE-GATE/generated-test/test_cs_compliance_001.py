# hotdocs-criterion: sha256:c51e6b687f02c17dc9e52f2defe541c0d614f94ebf2ee15fc4dbd76380f1ddf4
"""CS-COMPLIANCE-001: licensed-code risk never reaches main silently.

Generated code matching a known-licensed-code fingerprint above the
similarity threshold is blocked by the license scan. The scan result is
written into the provenance manifest's ``license_scan`` field whatever
the outcome, and the finding appears in the review packet built after
that run, also when the generation loop retried an earlier attempt that
failed verification. A later, separate run whose scan is clean replaces
the manifest's ``license_scan``, and its packet shows that clean result.
"""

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
MODEL = "anthropic:claude-sonnet-5"
HASH_BLOCKED_RUN = "sha256:" + "1" * 64
HASH_CLEAN_RUN = "sha256:" + "2" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Code under scan
# ---------------------------------------------------------------------------


def _licensed_code():
    lines = ["def gpl_reference_transform(seed_value):", "    acc_0 = seed_value"]
    for k in range(1, 61):
        lines.append(
            "    acc_" + str(k) + " = mix_step(acc_" + str(k - 1) + ", "
            + str(k) + ", " + str(7000 + k * 13) + ")"
        )
    lines.append("    return acc_60")
    lines.append("")
    lines.append("")
    lines.append("def mix_step(left_value, right_value, prime_value):")
    lines.append("    return (left_value * 31 + right_value * prime_value) % 65521")
    lines.append("")
    return "\n".join(lines)


LICENSED_CODE = _licensed_code()
CLEAN_CODE = (
    "def widget_greeting(person_name):\n"
    "    message_text = \"hello \" + person_name\n"
    "    return message_text.upper()\n"
)
DRAFT_CODE = "def widget_draft(item):\n    return item\n"


def _window_hashes(text):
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


# ---------------------------------------------------------------------------
# Fixture writing
# ---------------------------------------------------------------------------


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_spec_corpus(repo_root):
    base = repo_root / "specs" / "components" / SLUG
    _write(
        base / "component.md",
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
        "Greets people.\n",
    )
    _write(
        base / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\nThe widget greets a person by name.\n",
    )
    _write(
        base / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a name\n"
        "When the widget greets it\n"
        "Then the greeting holds the name\n"
        "```\n",
    )


def _write_fakes(repo_root, control_path, log_path):
    header = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "CONTROL = " + repr(str(control_path)) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPO = " + repr(str(repo_root)) + "\n"
        "\n"
        "\n"
        "def _control():\n"
        "    with open(CONTROL, encoding='utf-8') as handle:\n"
        "        return json.load(handle)\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(line + '\\n')\n"
        "\n"
        "\n"
    )

    provenance_checker = header + (
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance-checker current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance-checker current_provenance_key ' + component_id)\n"
        "    control = _control()\n"
        "    return {\n"
        "        'spec_bundle_hash': control['spec_bundle_hash'],\n"
        "        'gate_versions': {'compiler': '1.0.0'},\n"
        "        'spec_bundle_parts': {\n"
        "            'spec': control['spec_bundle_hash'],\n"
        "            'dependency_code': 'sha256:' + '0' * 64,\n"
        "        },\n"
        "    }\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance-checker check_provenance ' + component_id)\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'code_changes': [],\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "    }\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance-checker check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest'}\n"
    )

    spec_reviewer = header + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec-reviewer open_contradictions ' + component_id)\n"
        "    return []\n"
    )

    spec_bundle_assembler = header + (
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    _log('spec-bundle-assembler assemble ' + component_id + ' ' + str(mode))\n"
        "    control = _control()\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'mode': mode,\n"
        "        'spec_bundle_hash': control['spec_bundle_hash'],\n"
        "        'files': {},\n"
        "    }\n"
    )

    generation_loop = header + (
        "LICENSED = " + repr(LICENSED_CODE) + "\n"
        "CLEAN = " + repr(CLEAN_CODE) + "\n"
        "DRAFT = " + repr(DRAFT_CODE) + "\n"
        "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend):\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': 'stand-in'}\n"
        "\n"
        "    return test_author, judge\n"
        "\n"
        "\n"
        "def _generation_result(component_id, rel_path, code, spec_bundle_hash, model, mode, retry_feedback):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'files': {rel_path: code},\n"
        "        'spec_bundle_hash': spec_bundle_hash,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v1',\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': mode,\n"
        "        'generator_version': 'generator@3.0.0+v11',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "        'model_call_error': None,\n"
        "        'refused': False,\n"
        "    }\n"
        "\n"
        "\n"
        "def _report(component_id, overall):\n"
        "    result = 'pass' if overall == 'pass' else 'fail'\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'overall': overall,\n"
        "        'criteria': [\n"
        "            {'criterion_id': 'AC-WIDGET-001', 'kind': 'generated-test', 'result': result}\n"
        "        ],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "    }\n"
        "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    control = _control()\n"
        "    final_code = LICENSED if control['scan'] == 'licensed' else CLEAN\n"
        "    plan = []\n"
        "    if control['retry']:\n"
        "        plan.append((DRAFT, 'fail'))\n"
        "    plan.append((final_code, 'pass'))\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    module_name = slug.replace('-', '_')\n"
        "    rel_path = 'gen/' + slug + '/' + module_name + '.py'\n"
        "    target = Path(repo_root) / 'gen' / slug / (module_name + '.py')\n"
        "    target.parent.mkdir(parents=True, exist_ok=True)\n"
        "    attempts = []\n"
        "    feedback = sorted(retry_feedback or [])\n"
        "    generation_result = None\n"
        "    report = None\n"
        "    number = 0\n"
        "    for code, overall in plan:\n"
        "        number += 1\n"
        "        target.write_text(code, encoding='utf-8')\n"
        "        generation_result = _generation_result(\n"
        "            component_id, rel_path, code, control['spec_bundle_hash'], model, mode,\n"
        "            list(feedback) if feedback else None)\n"
        "        report = _report(component_id, overall)\n"
        "        failed = [] if overall == 'pass' else ['R-WIDGET-001']\n"
        "        attempt = {\n"
        "            'number': number,\n"
        "            'outcome': 'passed' if overall == 'pass' else 'verification_failed',\n"
        "            'retry_feedback': list(feedback),\n"
        "            'error_category': None,\n"
        "            'failed_requirements': failed,\n"
        "            'transcript_sha256': None,\n"
        "        }\n"
        "        attempts.append(attempt)\n"
        "        _log('generation-loop attempt ' + str(number) + ' ' + overall)\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(attempt, generation_result, report)\n"
        "        feedback = sorted(set(feedback) | set(failed))\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'passed': True,\n"
        "        'attempts': attempts,\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': report,\n"
        "        'surface_report': None,\n"
        "        'stop_reason': 'passed',\n"
        "    }\n"
    )

    provenance_tracker = header + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance-tracker write_attempt_record ' + component_id + ' ' + str(spec_bundle_hash))\n"
        "    return None\n"
        "\n"
        "\n"
        "def check_readiness(*args, **kwargs):\n"
        "    _log('provenance-tracker check_readiness')\n"
        "    components = {}\n"
        "    manifest_path = Path(REPO) / 'gen' / 'widget' / '.provenance.json'\n"
        "    ready = True\n"
        "    if manifest_path.is_file():\n"
        "        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))\n"
        "        license_scan = manifest.get('license_scan')\n"
        "        secret_scan = manifest.get('secret_scan')\n"
        "        blocked = bool((license_scan or {}).get('blocked')) or bool((secret_scan or {}).get('flagged'))\n"
        "        ready = not blocked\n"
        "        components['comp-widget'] = {\n"
        "            'component_id': 'comp-widget',\n"
        "            'ready': not blocked,\n"
        "            'provenance_hit': manifest.get('provenance_hit'),\n"
        "            'spec_bundle_hash': manifest.get('spec_bundle_hash'),\n"
        "            'verification_report': manifest.get('verification_report'),\n"
        "            'license_scan': license_scan,\n"
        "            'secret_scan': secret_scan,\n"
        "            'reasons': [],\n"
        "        }\n"
        "    return {'ready': ready, 'components': components, 'capabilities': {}}\n"
    )

    fakes = {
        "provenance-checker": provenance_checker,
        "spec-reviewer": spec_reviewer,
        "spec-bundle-assembler": spec_bundle_assembler,
        "generation-loop": generation_loop,
        "provenance-tracker": provenance_tracker,
    }
    for slug, source in fakes.items():
        _write(repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"), source)


def _git_init(repo_root):
    try:
        run = lambda *a: subprocess.run(
            ["git", *a], cwd=str(repo_root), capture_output=True, check=False
        )
        run("init", "-q")
        run("symbolic-ref", "HEAD", "refs/heads/main")
        run("add", "-A")
        run(
            "-c", "user.name=test", "-c", "user.email=test@example.invalid",
            "commit", "-q", "-m", "fixture",
        )
    except (FileNotFoundError, OSError):
        pass


def _set_control(control_path, scan, retry, spec_bundle_hash):
    control_path.write_text(
        json.dumps({"scan": scan, "retry": retry, "spec_bundle_hash": spec_bundle_hash}),
        encoding="utf-8",
    )


def _log_lines(log_path):
    if not log_path.is_file():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def _read_manifest(path):
    assert path.is_file(), "provenance manifest missing: " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def _widget_license_entries(packet):
    flags = field(packet, "compliance_flags")
    entries = field(flags, "license_scan")
    return [e for e in entries if field(e, "component_id") == COMPONENT_ID]


# ---------------------------------------------------------------------------
# The test
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("retry", [False, True], ids=["single-attempt", "retried-attempt"])
def test_cs_compliance_001_licensed_code_blocked_recorded_and_surfaced(tmp_path, monkeypatch, retry):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    control_path = tmp_path / "control.json"
    log_path = tmp_path / "calls.log"
    corpus_path = tmp_path / "license-corpus.json"

    _write_spec_corpus(repo_root)
    _write_fakes(repo_root, control_path, log_path)
    _git_init(repo_root)

    corpus = {
        "corpus_version": 1,
        "block_threshold": 0.70,
        "entries": [
            {
                "reference_id": "ref-gpl-001",
                "license_family": "GPL",
                "risk_tier": "high",
                "hashes": _window_hashes(LICENSED_CODE),
            }
        ],
    }
    corpus_path.write_text(json.dumps(corpus), encoding="utf-8")
    assert not set(_window_hashes(CLEAN_CODE)) & set(corpus["entries"][0]["hashes"])

    monkeypatch.setenv("VAR_LICENSE_CORPUS_PATH", str(corpus_path))
    monkeypatch.delenv("VAR_COMPLIANCE_WEBHOOK_URL", raising=False)
    monkeypatch.chdir(repo_root)

    gen_manifest_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest_path = repo_root / "verification" / SLUG / ".provenance.json"
    expected_attempts = 2 if retry else 1

    # ---- Run 1: generated code matches the licensed fingerprint ----------
    _set_control(control_path, "licensed", retry, HASH_BLOCKED_RUN)
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    lines = _log_lines(log_path)
    attempt_lines = [l for l in lines if l.startswith("generation-loop attempt ")]
    assert len(attempt_lines) == expected_attempts, lines
    if retry:
        assert attempt_lines[0].endswith(" fail")
    assert attempt_lines[-1].endswith(" pass")
    record_lines = [l for l in lines if l.startswith("provenance-tracker write_attempt_record ")]
    assert len(record_lines) == expected_attempts, lines

    assert field(result, "provenance_hit") is False
    assert len(field(result, "attempts")) == expected_attempts

    scan = field(result, "license_scan")
    assert field(scan, "evaluated") is True
    assert field(scan, "blocked") is True, "licensed-code match must block the merge"
    assert field(scan, "similarity_score") >= field(scan, "block_threshold")
    assert field(scan, "gate_version") == license_scanner.gate_version(repo_root)
    blocked_score = field(scan, "similarity_score")

    for manifest_path in (gen_manifest_path, ver_manifest_path):
        manifest = _read_manifest(manifest_path)
        recorded = manifest["license_scan"]
        assert isinstance(recorded, dict)
        assert recorded["blocked"] is True
        assert recorded["evaluated"] is True
        assert recorded["similarity_score"] == blocked_score
        assert manifest["attempts"] == expected_attempts
        assert len(manifest["attempt_history"]) == expected_attempts

    readiness_before = len([l for l in _log_lines(log_path) if l == "provenance-tracker check_readiness"])
    packet = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    readiness_after = len([l for l in _log_lines(log_path) if l == "provenance-tracker check_readiness"])
    assert readiness_after > readiness_before, "packet must read flags from provenance-tracker"

    entries = _widget_license_entries(packet)
    assert entries, "the license finding must appear in the review packet"
    blocked_entries = [e for e in entries if field(field(e, "result"), "blocked") is True]
    assert blocked_entries, entries
    assert field(field(blocked_entries[0], "result"), "similarity_score") == blocked_score

    # ---- Run 2: a later, separate run whose scan is clean ----------------
    _set_control(control_path, "clean", False, HASH_CLEAN_RUN)
    result2 = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    scan2 = field(result2, "license_scan")
    assert field(scan2, "evaluated") is True
    assert field(scan2, "blocked") is False
    clean_score = field(scan2, "similarity_score")
    assert clean_score < field(scan2, "block_threshold")

    for manifest_path in (gen_manifest_path, ver_manifest_path):
        manifest2 = _read_manifest(manifest_path)
        recorded2 = manifest2["license_scan"]
        assert recorded2["blocked"] is False, "clean scan must replace the manifest's license_scan"
        assert recorded2["evaluated"] is True
        assert recorded2["similarity_score"] == clean_score
        assert manifest2["spec_bundle_hash"] == HASH_CLEAN_RUN

    readiness_before = len([l for l in _log_lines(log_path) if l == "provenance-tracker check_readiness"])
    packet2 = review_packet_builder.build_review_packet([COMPONENT_ID], repo_root)
    readiness_after = len([l for l in _log_lines(log_path) if l == "provenance-tracker check_readiness"])
    assert readiness_after > readiness_before

    entries2 = _widget_license_entries(packet2)
    for entry in entries2:
        entry_result = field(entry, "result")
        assert field(entry_result, "blocked") is False, "stale blocked flag shown after a clean run"
        assert field(entry_result, "similarity_score") == clean_score