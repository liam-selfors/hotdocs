# hotdocs-criterion: sha256:444927c95e1cb03a7baa266beb7aa66f6ebfa37565e5530728e86b973753c644
import json
from pathlib import Path

import capability_scenario_verifier


GHERKIN = (
    "Given a capability value\n"
    "When nothing happens\n"
    "Then the value holds\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _Sentinel:
    def __repr__(self):
        return "<sentinel-backend>"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, iface_text):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n",
    )
    _write(
        repo_root / "specs" / "components" / slug / "interface" / "library.md",
        iface_text,
    )
    _write(
        repo_root / "gen" / slug / (slug + ".py"),
        "def value():\n    return 1\n",
    )


def _build_fixture(repo_root, log_path):
    _write(repo_root / "specs" / "glossary.md", "GLOSS")
    _component(repo_root, "foo", "FOO_IFACE")
    _component(repo_root, "bar", "BAR_IFACE")

    cap_text = (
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
        + GHERKIN
        + "```\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", cap_text)

    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"repo_root\": None if repo_root is None else str(repo_root),\n"
        "        \"backend_id\": id(llm_backend),\n"
        "        \"backend_repr\": repr(llm_backend),\n"
        "        \"bundle\": dict(bundle),\n"
        "    }\n"
        "    with open(LOG_PATH, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(record, default=str) + \"\\n\")\n"
        "    rel = \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\"\n"
        "    content = \"def test_x():\\n    assert True\\n\"\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(content, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": bundle[\"component_id\"],\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": rel, \"content\": content},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return cap_text


def test_ac_scenario_010_author_test_receives_capability_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_calls.log"
    cap_text = _build_fixture(repo_root, log_path)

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
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["backend_id"] == id(sentinel)
    assert call["backend_repr"] == "<sentinel-backend>"

    bundle = call["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] == "P-X"
    assert bundle["criterion_text"].strip() == GHERKIN.strip()
    assert cap_text.strip() in bundle["requirement_text"]
    assert bundle["glossary"] == "GLOSS"
    assert bundle["dependency_interfaces"] == {}
    assert bundle["module_names"] == ["bar", "foo"]

    interface = bundle["interface"]
    positions = []
    start = 0
    for token in ("## comp-bar", "BAR_IFACE", "## comp-foo", "FOO_IFACE"):
        idx = interface.find(token, start)
        assert idx >= 0, (token, interface)
        positions.append(idx)
        start = idx + len(token)
    assert positions == sorted(positions)