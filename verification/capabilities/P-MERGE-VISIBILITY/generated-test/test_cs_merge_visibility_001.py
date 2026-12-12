# hotdocs-criterion: sha256:ee0bc63a750a58dd75a565e0b85557a845c9be47b632683addfd2fbcb4439b41
"""CS-MERGE-VISIBILITY-001: merge status is visible and recoverable.

Three unsealed components; two generate and verify, one fails
verification.  After a spec edit and a second generation of the failing
component, provenance-tracker's live query shows the two untouched
components still ready (provenance hits, not regenerated) alongside the
third's fresh result, all without any earlier CLI output.
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path

import llm_vision  # noqa: F401  (module under test, per the bundle)
import provenance_tracker
import provenance_tracker_ui  # noqa: F401
import ui_style  # noqa: F401


SLUGS = ["alpha", "beta", "gamma"]
IDS = ["comp-" + s for s in SLUGS]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in provenance-checker.  It never seals anything and answers every
# question live from disk: a component is a provenance hit exactly when a
# manifest exists under <repo_root>/fake-manifests/<slug>.json whose recorded
# key equals the hash of the component's current spec directory.
# ---------------------------------------------------------------------------
FAKE_CHECKER_SOURCE = (
    "import hashlib\n"
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "_REPO = Path(__file__).resolve().parents[2]\n"
    "\n"
    "def _log(line):\n"
    "    with open(_REPO / 'fake_calls.log', 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "def _slug(args, kwargs):\n"
    "    values = list(args) + list(kwargs.values())\n"
    "    for v in values:\n"
    "        if isinstance(v, dict):\n"
    "            for k in ('component_id', 'id'):\n"
    "                if isinstance(v.get(k), str):\n"
    "                    v = v[k]\n"
    "                    break\n"
    "        if isinstance(v, str) and not v.startswith('sha256:'):\n"
    "            return v[5:] if v.startswith('comp-') else v\n"
    "    raise ValueError('no component id in call')\n"
    "\n"
    "def _spec_hash(slug):\n"
    "    base = _REPO / 'specs' / 'components' / slug\n"
    "    h = hashlib.sha256()\n"
    "    for p in sorted(base.rglob('*')):\n"
    "        if p.is_file():\n"
    "            h.update(p.relative_to(base).as_posix().encode('utf-8'))\n"
    "            h.update(b'\\0')\n"
    "            h.update(p.read_bytes())\n"
    "            h.update(b'\\0')\n"
    "    return 'sha256:' + h.hexdigest()\n"
    "\n"
    "def current_sealed_key(*args, **kwargs):\n"
    "    _log('current_sealed_key ' + _slug(args, kwargs))\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(*args, **kwargs):\n"
    "    slug = _slug(args, kwargs)\n"
    "    _log('current_provenance_key ' + slug)\n"
    "    return _spec_hash(slug)\n"
    "\n"
    "def _result(slug):\n"
    "    key = _spec_hash(slug)\n"
    "    manifest_path = _REPO / 'fake-manifests' / (slug + '.json')\n"
    "    manifest = None\n"
    "    if manifest_path.is_file():\n"
    "        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))\n"
    "    hit = manifest is not None and manifest.get('provenance_key') == key\n"
    "    if hit:\n"
    "        return {\n"
    "            'component_id': 'comp-' + slug,\n"
    "            'hit': True,\n"
    "            'provenance_key': key,\n"
    "            'manifest_path': str(manifest_path),\n"
    "            'manifest': manifest,\n"
    "            'verification_report': manifest['verification_report'],\n"
    "            'license_scan': {'blocked': False, 'findings': []},\n"
    "            'secret_scan': {'flagged': False, 'matches': []},\n"
    "            'reason': None,\n"
    "        }\n"
    "    return {\n"
    "        'component_id': 'comp-' + slug,\n"
    "        'hit': False,\n"
    "        'provenance_key': key,\n"
    "        'manifest_path': None,\n"
    "        'manifest': None,\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'reason': 'no provenance for current spec state (no manifest)',\n"
    "    }\n"
    "\n"
    "def check_provenance(*args, **kwargs):\n"
    "    slug = _slug(args, kwargs)\n"
    "    _log('check_provenance ' + slug)\n"
    "    return _result(slug)\n"
    "\n"
    "def check_sealed_provenance(*args, **kwargs):\n"
    "    slug = _slug(args, kwargs)\n"
    "    _log('check_sealed_provenance ' + slug)\n"
    "    return _result(slug)\n"
)

FAKE_SECRET_SCANNER_SOURCE = (
    "def scan(repo_root):\n"
    "    return {'flagged': False, 'matches': []}\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    for slug in SLUGS:
        upper = slug.upper()
        base = repo_root / "specs" / "components" / slug
        write(
            base / "component.md",
            "---\n"
            "id: comp-" + slug + "\n"
            "title: " + slug.capitalize() + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "kind: python\n"
            "sealed: false\n"
            "depends_on: []\n"
            "---\n"
            "\n"
            "# " + slug.capitalize() + "\n"
            "\n"
            "A fixture component.\n",
        )
        write(
            base / "requirements" / ("R-" + upper + "-001.md"),
            "# R-" + upper + "-001\n\nThe component returns a value.\n",
        )
        write(
            base / "acceptance" / ("AC-" + upper + "-001.md"),
            "# AC-" + upper + "-001\n\nCovers: R-" + upper + "-001\n\n"
            "Given nothing\nWhen called\nThen it returns a value\n",
        )
        write(base / "interface" / "library.md", "# Library\n\n```\nrun() -> int\n```\n")
        write(base / "constraints.md", "# Constraints\n\nNone.\n")

    graph = {
        "nodes": [{"id": cid, "kind": "component"} for cid in IDS],
        "edges": [],
    }
    write(repo_root / "verification" / "corpus-graph.json", json.dumps(graph))

    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", FAKE_CHECKER_SOURCE)
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", FAKE_SECRET_SCANNER_SOURCE)


def spec_hash(repo_root, slug):
    base = repo_root / "specs" / "components" / slug
    h = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(base).as_posix().encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return "sha256:" + h.hexdigest()


def verification_report(slug, overall):
    rid = "R-" + slug.upper() + "-001"
    result = "pass" if overall == "pass" else "fail"
    criterion = {
        "criterion_id": "AC-" + slug.upper() + "-001",
        "covers": rid,
        "result": result,
    }
    if result == "fail":
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": "comp-" + slug,
        "overall": overall,
        "requirement_results": {rid: result},
        "criteria": [criterion],
    }


def generation_result(slug):
    return {
        "component_id": "comp-" + slug,
        "files": ["gen/" + slug + "/" + slug + ".py"],
        "model": "anthropic:claude-opus-5-5",
        "model_call_error": None,
    }


def generate(repo_root, slug, overall):
    """Simulate one `hotdocs generate` of a component: an attempt record,
    plus a provenance manifest only when verification passed."""
    key = spec_hash(repo_root, slug)
    report = verification_report(slug, overall)
    provenance_tracker.write_attempt_record(
        "comp-" + slug, generation_result(slug), report, key, repo_root
    )
    if overall == "pass":
        write(
            repo_root / "fake-manifests" / (slug + ".json"),
            json.dumps({"provenance_key": key, "verification_report": report}),
        )


def attempt_files(repo_root, component_id):
    d = repo_root / ".hotdocs" / "attempts" / component_id
    return sorted(d.glob("*.json")) if d.is_dir() else []


def run_verify_cli(repo_root):
    out = io.StringIO()
    code = None
    with contextlib.redirect_stdout(out):
        try:
            code = provenance_tracker.main(
                ["verify", "--format=json", "--repo-root=" + str(repo_root)]
            )
        except SystemExit as exc:
            code = exc.code
    return code, json.loads(out.getvalue())


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    # Step 1: alpha and beta generate and verify; gamma fails verification.
    generate(repo_root, "alpha", "pass")
    generate(repo_root, "beta", "pass")
    generate(repo_root, "gamma", "fail")

    first = provenance_tracker.check_readiness(repo_root)
    components = field(first, "components")
    assert set(components.keys()) == set(IDS)
    assert field(first, "ready") is False
    assert field(field(components, "comp-alpha") if not isinstance(components, dict) else components["comp-alpha"], "hit") is True
    assert field(components["comp-beta"], "hit") is True
    assert field(components["comp-gamma"], "hit") is False

    reasons = list(field(first, "not_ready_reasons"))
    gamma_reasons = [r for r in reasons if "comp-gamma" in r]
    assert gamma_reasons, reasons
    assert all(r.strip() for r in gamma_reasons)
    assert not any("comp-alpha" in r or "comp-beta" in r for r in reasons), reasons

    first_keys = {
        cid: field(components[cid], "provenance_key")
        for cid in ("comp-alpha", "comp-beta")
        if has_field(components[cid], "provenance_key")
    }

    # The failing component's retry feedback is recoverable from the record.
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == ["R-GAMMA-001"]

    # The same answer is available later from the CLI, independent of any
    # earlier run's output.
    code, cli_first = run_verify_cli(repo_root)
    assert code == 1
    assert cli_first["ready"] is False
    assert any("comp-gamma" in r for r in cli_first["not_ready_reasons"])
    assert cli_first["components"]["comp-alpha"]["hit"] is True
    assert cli_first["components"]["comp-beta"]["hit"] is True
    assert cli_first["components"]["comp-gamma"]["hit"] is False

    # Step 2: edit the failing component's spec and generate it again.
    req = repo_root / "specs" / "components" / "gamma" / "requirements" / "R-GAMMA-001.md"
    write(req, "# R-GAMMA-001\n\nThe component returns a positive integer value.\n")
    generate(repo_root, "gamma", "pass")

    second = provenance_tracker.check_readiness(repo_root)
    components2 = field(second, "components")
    assert set(components2.keys()) == set(IDS)
    for cid in IDS:
        assert field(components2[cid], "hit") is True, cid
    assert field(second, "ready") is True
    assert list(field(second, "not_ready_reasons")) == []

    # The unchanged components are the same provenance hits as before,
    # not regenerated: same keys, and still exactly one attempt each.
    for cid, key in first_keys.items():
        assert field(components2[cid], "provenance_key") == key
    assert len(attempt_files(repo_root, "comp-alpha")) == 1
    assert len(attempt_files(repo_root, "comp-beta")) == 1
    assert len(attempt_files(repo_root, "comp-gamma")) == 2

    # The third's fresh result has no outstanding failures.
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == []

    code, cli_second = run_verify_cli(repo_root)
    assert code == 0
    assert cli_second["ready"] is True
    assert cli_second["not_ready_reasons"] == []

    # The stand-in was actually consulted, and nothing was treated as sealed.
    log = (repo_root / "fake_calls.log").read_text(encoding="utf-8")
    assert "check_provenance" in log or "current_provenance_key" in log
    assert "check_sealed_provenance" not in log