# hotdocs-criterion: sha256:c9df1a054d348f1bdaefcbddb21e54b738e498480c217434db05fe127088bf79
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def _plant_fake_dependencies(repo_root):
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle['criterion_id']\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/' + name,\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def _build_fixture(repo_root, kind, gherkin):
    _plant_python_adapter(repo_root)
    _plant_fake_dependencies(repo_root)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def run():\n    return 1\n",
    )
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + gherkin +
        "```\n",
    )


def _copy_real_compiler(repo_root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1]
        / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    dst = repo_root / "pipeline" / "criterion-compiler"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))


def _only_scenario(report):
    capability = field(report, "P-X")
    scenarios = field(capability, "scenarios")
    assert len(scenarios) == 1
    return scenarios[0]


def test_model_call_error_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(
        repo_root,
        "generated-test",
        "Given a thing\nWhen it runs\nThen it works\n",
    )

    def test_author(bundle):
        return {
            "model_call_error": {"category": "auth", "message": "401 from backend"},
            "file": None,
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=test_author
    )
    entry = _only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    assert field(entry, "reason") == "auth: 401 from backend"


def test_compile_error_reason(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _copy_real_compiler(repo_root)
    _build_fixture(
        repo_root,
        "compiled",
        "Given a wizard appears\nWhen the moon rises\nThen the dragon sleeps\n",
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )
    entry = _only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "result") == "fail"
    reason = field(entry, "reason")
    assert isinstance(reason, str)
    assert reason.strip() != ""


def test_passing_entry_is_exact(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(
        repo_root,
        "generated-test",
        "Given a thing\nWhen it runs\nThen it works\n",
    )

    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=test_author
    )
    entry = _only_scenario(report)
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "pass"
    if isinstance(entry, dict):
        assert entry == {"id": "CS-X-001", "kind": "generated-test", "result": "pass"}
    else:
        assert not has_field(entry, "reason") or getattr(entry, "reason") is None