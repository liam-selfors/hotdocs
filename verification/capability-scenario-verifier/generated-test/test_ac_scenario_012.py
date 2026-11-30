# hotdocs-criterion: sha256:b6fc0fa5f449988078af231a1efd6504fb2afc7e9839c776860c09a48eade62e
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake_calls.log"

    # Planted python adapter, so nothing depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component, unsealed, with its code under gen/<slug>/.
    _write(
        repo_root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "A widget.\n",
    )
    _write(
        repo_root / "gen" / "widget" / "widget.py",
        "def run():\n    return 1\n",
    )

    # The capability, with exactly one scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    failing_test = "def test_x():\n    assert False\n"

    # Fake test-author: authors a test that fails.
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "CONTENT = " + repr(failing_test) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle['criterion_id']\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('author_test ' + str(cid) + '\\n')\n"
        "    rel = 'verification/capabilities/P-X/generated-test/test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT)\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': rel, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('complete\\n')\n"
        "    return {\n"
        "        'text': 'fail',\n"
        "        'model': model,\n"
        "        'backend': 'fake',\n"
        "        'model_call_error': None,\n"
        "    }\n",
    )

    return repo_root, log_path


def _overall(result):
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = field(report, CAP_ID)
    return field(entry, "overall")


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def test_recorded_failure_is_a_hit_and_not_rerun(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)

    # Given a fresh run whose only scenario fails
    first = capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, model="fake-model", seed=0
    )

    # Then the record exists with that failing report, hit is false,
    # and the returned report's overall is "fail"
    assert field(first, "hit") is False
    assert _overall(first) == "fail"

    record_path = (
        repo_root / "verification" / "capabilities" / CAP_ID / ".provenance.json"
    )
    assert record_path.is_file()
    record = json.loads(record_path.read_text())
    assert isinstance(record, dict)
    recorded_report = record["capability_scenario_report"]
    assert recorded_report[CAP_ID]["overall"] == "fail"
    returned_report = field(first, "capability_scenario_report")
    returned_entry = field(returned_report, CAP_ID)
    assert field(returned_entry, "overall") == recorded_report[CAP_ID]["overall"]

    # The fresh run did exercise the fakes.
    assert len(_calls(log_path)) >= 1

    # Reset the call log; code is unchanged.
    if log_path.exists():
        log_path.unlink()

    # When check_capability_provenance is called
    checked = capability_scenario_verifier.check_capability_provenance(
        CAP_ID, repo_root
    )
    # ... and then run_capability_gates with model None
    gated = capability_scenario_verifier.run_capability_gates(
        CAP_ID, repo_root, model=None
    )

    # Then both report hit true with overall "fail"
    assert field(checked, "hit") is True
    assert _overall(checked) == "fail"
    assert field(gated, "hit") is True
    assert _overall(gated) == "fail"

    # ... and no fake module was called
    assert _calls(log_path) == []