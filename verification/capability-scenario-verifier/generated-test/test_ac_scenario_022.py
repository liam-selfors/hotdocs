# hotdocs-criterion: sha256:337cce1b319e46739cadd4b963dc60841b6c922d3f7511c35e149bc39099ae0f
import sys
from collections.abc import Mapping
from pathlib import Path

import capability_scenario_verifier


PASS_SOURCE = "def test_x():\n    assert True\n"
FAIL_SOURCE = "def test_x():\n    assert False\n"


def field(value, name):
    if isinstance(value, (dict, Mapping)):
        return value[name]
    return getattr(value, name)


def has_field(value, name):
    if isinstance(value, (dict, Mapping)):
        return name in value
    return hasattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _adapter_source(ok):
    if ok:
        return (
            "import sys\n"
            "\n"
            "\n"
            "def provision(repo_root):\n"
            "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
            "            \"interpreter\": sys.executable}\n"
        )
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": False, \"reason\": \"python environment: no lock\", \"versions\": {},\n"
        "            \"lockfile_sha256\": None, \"interpreter\": None}\n"
    )


def _compiler_source(source, log_path):
    return (
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id=None, covers=None, kind=None, gherkin=None, file=None):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "def compile_criterion(parsed, surface=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('compile\\n')\n"
        "    return {'status': 'compiled', 'source': " + repr(source) + "}\n"
    )


def _test_author_source(log_path):
    return (
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    return {\n"
        "        'component_id': None,\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/test_cs_x_001.py',\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log_path):
    return (
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
    )


def _build_repo(tmp_path, source, adapter_ok=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()

    # Realizing component (not sealed: it realizes P-X).
    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n",
    )
    _write(repo_root / "gen" / "x" / "x.py", "def x():\n    return 1\n")

    # Capability with one compiled scenario.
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
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a value is 1\n"
        "When nothing happens\n"
        "Then result equals 1\n"
        "```\n",
    )

    # Planted python adapter.
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", _adapter_source(adapter_ok))

    # Fake criterion compiler.
    _write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        _compiler_source(source, logs / "compiler.log"),
    )

    # Fake test-author and llm-endpoint, which must never be called.
    _write(repo_root / "gen" / "test-author" / "test_author.py",
           _test_author_source(logs / "model.log"))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
           _llm_endpoint_source(logs / "model.log"))

    committed = _write(
        repo_root / "verification" / "capabilities" / "P-X" / "compiled" / "test_cs_x_001.py",
        "# old",
    )
    return repo_root, logs, committed


def _scenario(report, scenario_id):
    cap = field(report, "P-X")
    scenarios = field(cap, "scenarios")
    matches = [s for s in scenarios if field(s, "id") == scenario_id]
    assert len(matches) == 1, scenarios
    return cap, matches[0]


def test_compiled_scenario_passes_and_committed_file_untouched(tmp_path):
    repo_root, logs, committed = _build_repo(tmp_path, PASS_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    cap, entry = _scenario(report, "CS-X-001")
    assert field(entry, "result") == "pass", entry
    assert field(cap, "overall") == "pass", cap
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not (logs / "model.log").exists()


def test_compiled_scenario_fails_when_test_fails(tmp_path):
    repo_root, logs, committed = _build_repo(tmp_path, FAIL_SOURCE)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    _cap, entry = _scenario(report, "CS-X-001")
    assert field(entry, "result") == "fail", entry
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not (logs / "model.log").exists()


def test_compiled_scenario_fails_with_environment_when_provision_fails(tmp_path):
    repo_root, logs, committed = _build_repo(tmp_path, PASS_SOURCE, adapter_ok=False)

    report = capability_scenario_verifier.rerun_capability_scenarios("P-X", repo_root)

    _cap, entry = _scenario(report, "CS-X-001")
    assert field(entry, "result") == "fail", entry
    assert has_field(entry, "environment"), entry
    assert field(entry, "environment") is True, entry
    assert committed.read_text(encoding="utf-8") == "# old"
    assert not (logs / "model.log").exists()