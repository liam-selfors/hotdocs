# hotdocs-criterion: sha256:cf74912959ed3d2a14cf5f7357719b00f79cddcd4e492218905496ca0e46a2ae
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


EXPECTED_RECORD_KEYS = {
    "capability_id",
    "gate_version",
    "content_hash",
    "environment",
    "realizing_components",
    "capability_scenario_report",
    "model",
    "seed",
}

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def entry(mapping, key):
    if isinstance(mapping, dict):
        return mapping[key]
    return mapping[key]


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(root, marker_path, author_log, llm_log):
    repo_root = root / "repo"
    repo_root.mkdir(parents=True)

    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n    return 1\n",
    )

    write(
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
        "Given a foo\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )

    test_content = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    Path(" + repr(str(marker_path)) + ").write_text('ran')\n"
        "    assert True\n"
    )

    author_source = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "PATH = " + repr(TEST_PATH) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'criterion_id': bundle['criterion_id'],\n"
        "                             'model': model, 'seed': seed}) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id', 'comp-foo'),\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': PATH, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", author_source)

    llm_source = (
        "LOG = " + repr(str(llm_log)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", llm_source)

    return repo_root


def snapshot(repo_root):
    files = {}
    for p in sorted(Path(repo_root).rglob("*")):
        if "__pycache__" in p.parts or not p.is_file():
            continue
        files[str(p.relative_to(repo_root))] = p.read_bytes()
    return files


def test_fresh_run_writes_record_then_check_hits(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    marker = logs / "scenario-ran.txt"
    author_log = logs / "author.log"
    llm_log = logs / "llm.log"
    repo_root = build_fixture(tmp_path, marker, author_log, llm_log)

    record_path = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    assert not record_path.exists()

    result = capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=2
    )

    # The scenario's test was authored and run.
    assert author_log.is_file()
    assert marker.is_file(), "the scenario's generated test was not run"

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    cap = entry(report, "P-X")
    assert field(cap, "overall") == "pass"

    assert record_path.is_file()
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    assert set(record.keys()) == EXPECTED_RECORD_KEYS
    assert record["model"] == "m"
    assert record["seed"] == 2

    check = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(check, "hit") is True


def test_miss_without_model_raises_and_touches_nothing(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    marker = logs / "scenario-ran.txt"
    author_log = logs / "author.log"
    llm_log = logs / "llm.log"
    repo_root = build_fixture(tmp_path, marker, author_log, llm_log)

    before = snapshot(repo_root)

    with pytest.raises(capability_scenario_verifier.ModelRequiredError):
        capability_scenario_verifier.run_capability_gates("P-X", repo_root)

    assert not author_log.exists()
    assert not llm_log.exists()
    assert not marker.exists()

    after = snapshot(repo_root)
    assert after == before
    assert not (
        repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    ).exists()