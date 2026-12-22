# hotdocs-criterion: sha256:b6d379f8b2428dd15875732fa0be7074b34bcbb7896c906470293089ff634293
import json
import sys
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing\nWhen it runs\nThen it passes\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, iface_text):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug + "\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug + "\n",
    )
    _write(
        repo_root / "specs" / "components" / slug / "interface" / "library.md",
        iface_text,
    )
    _write(
        repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"),
        "def hello():\n    return " + repr(slug) + "\n",
    )


def _build_repo(repo_root, log_path):
    # planted python adapter
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    _component(repo_root, "foo", "FOO_IFACE\n")
    _component(repo_root, "bar", "BAR_IFACE\n")

    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    capability_text = (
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
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + GHERKIN
        + "```\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", capability_text)

    test_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"

    author_src = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "PATH = " + repr(test_path) + "\n"
        "CONTENT = " + repr(test_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'repo_root': None if repo_root is None else str(repo_root),\n"
        "        'backend_id': id(llm_backend),\n"
        "        'backend_is_none': llm_backend is None,\n"
        "        'bundle': dict(bundle),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(record, default=str) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
        "        'criterion_id': bundle.get('criterion_id') if isinstance(bundle, dict) else None,\n"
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
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    return capability_text


def test_ac_scenario_010_author_test_receives_capability_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_log.jsonl"
    capability_text = _build_repo(repo_root, log_path)

    def sentinel_backend(prompt, model, **params):
        raise AssertionError("the sentinel backend must not be called")

    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=3, llm_backend=sentinel_backend
    )

    assert log_path.is_file(), "author_test was never called"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1, lines
    record = json.loads(lines[0])

    assert record["model"] == "m"
    assert record["seed"] == 3
    assert record["repo_root"] is not None
    assert Path(record["repo_root"]).resolve() == repo_root.resolve()
    assert record["backend_is_none"] is False
    assert record["backend_id"] == id(sentinel_backend)

    bundle = record["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] == "P-X"
    assert bundle["criterion_text"].strip() == GHERKIN.strip()
    assert capability_text in bundle["requirement_text"]
    assert bundle["glossary"] == "GLOSS"
    assert bundle["dependency_interfaces"] == {}
    assert bundle["module_names"] == ["bar", "foo"]

    interface = bundle["interface"]
    i_bar_head = interface.find("## comp-bar")
    assert i_bar_head != -1, interface
    i_bar = interface.find("BAR_IFACE", i_bar_head)
    assert i_bar != -1, interface
    i_foo_head = interface.find("## comp-foo", i_bar)
    assert i_foo_head != -1, interface
    i_foo = interface.find("FOO_IFACE", i_foo_head)
    assert i_foo != -1, interface
    assert i_bar_head < i_bar < i_foo_head < i_foo