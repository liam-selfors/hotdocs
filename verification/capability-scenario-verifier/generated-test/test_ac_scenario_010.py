# hotdocs-criterion: sha256:e330e9b8415df47fca8656ada79aec679e60f66b92892b768a80f40b1bd6e70e
import json
import sys
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing\nWhen it runs\nThen it passes"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, iface_text):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Component " + slug + "\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# comp-" + slug + "\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / slug / "interface" / "library.md",
        iface_text,
    )
    _write(
        repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"),
        "def value():\n    return 1\n",
    )


class _Sentinel:
    def __call__(self, prompt, model, **params):
        return {"text": "", "model": model, "backend": "sentinel", "model_call_error": None}

    def __repr__(self):
        return "<sentinel-backend>"


def test_ac_scenario_010(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_log.jsonl"

    _component(repo_root, "foo", "FOO_IFACE")
    _component(repo_root, "bar", "BAR_IFACE")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    capability_text = (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "Capability X does a thing.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        + GHERKIN + "\n"
        "```\n"
    )
    capability_path = repo_root / "specs" / "product" / "x.md"
    _write(capability_path, capability_text)

    # The planted python adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author.
    result_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    result_content = "def test_x():\n    assert True\n"
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT_PATH = " + repr(result_path) + "\n"
        "RESULT_CONTENT = " + repr(result_content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        'bundle': dict(bundle),\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'repo_root': str(repo_root),\n"
        "        'backend_id': id(llm_backend),\n"
        "        'backend_repr': repr(llm_backend),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record, default=str) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / RESULT_PATH\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(RESULT_CONTENT, encoding='utf-8')\n"
        "    return {'model_call_error': None,\n"
        "            'file': {'path': RESULT_PATH, 'content': RESULT_CONTENT}}\n",
    )

    # Fake llm-endpoint.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'ok', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )

    sentinel = _Sentinel()

    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=3, llm_backend=sentinel
    )

    assert log_path.is_file(), "author_test was never called"
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1, lines
    call = json.loads(lines[0])

    assert call["model"] == "m"
    assert call["seed"] == 3
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["backend_id"] == id(sentinel)
    assert call["backend_repr"] == "<sentinel-backend>"

    bundle = call["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] == "P-X"
    assert bundle["criterion_text"].strip() == GHERKIN.strip()
    assert capability_text.strip() in bundle["requirement_text"]
    assert bundle["glossary"] == "GLOSS"
    assert bundle["dependency_interfaces"] == {}
    assert bundle["module_names"] == ["bar", "foo"]

    interface = bundle["interface"]
    positions = []
    start = 0
    for needle in ("## comp-bar", "BAR_IFACE", "## comp-foo", "FOO_IFACE"):
        idx = interface.find(needle, start)
        assert idx >= 0, (needle, interface)
        positions.append(idx)
        start = idx + len(needle)
    assert positions == sorted(positions)