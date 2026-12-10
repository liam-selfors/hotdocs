# hotdocs-criterion: sha256:3012bba6f9c05b72e25ddd9422384a4d5a0fae001f0f6d1dcc2da05304fac3ac
import json
import sys
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing\nWhen it runs\nThen it passes"


class _Sentinel:
    hotdocs_sentinel = "sentinel-backend-ac-scenario-010"

    def __call__(self, prompt, model, **params):
        return {
            "text": "",
            "model": model,
            "backend": "sentinel",
            "model_call_error": None,
        }


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(slug):
    return (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + slug.capitalize() + "\n"
        + "status: draft\n"
        + "owners: [team]\n"
        + "realizes: [P-X]\n"
        + "sealed: false\n"
        + "---\n"
        + "\n"
        + "# " + slug.capitalize() + "\n"
    )


def _build_fixture(repo_root, log_path):
    # Components
    for slug, iface in (("foo", "FOO_IFACE"), ("bar", "BAR_IFACE")):
        _write(repo_root / "specs" / "components" / slug / "component.md", _component_md(slug))
        _write(repo_root / "specs" / "components" / slug / "interface" / "library.md", iface)
        _write(repo_root / "gen" / slug / (slug + ".py"), "VALUE = 1\n")

    # Glossary
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    # Capability
    cap_text = (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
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
        + GHERKIN + "\n"
        "```\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", cap_text)

    # Planted python adapter
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author
    rel = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    content = "def test_x():\n    assert True\n"
    fake_author = (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REL = " + repr(rel) + "\n"
        "CONTENT = " + repr(content) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    rec = {\n"
        "        \"bundle\": dict(bundle),\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"repo_root\": str(repo_root),\n"
        "        \"backend_id\": id(llm_backend),\n"
        "        \"backend_marker\": getattr(llm_backend, \"hotdocs_sentinel\", None),\n"
        "    }\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(rec, default=str) + \"\\n\")\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / REL\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT, encoding=\"utf-8\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\"),\n"
        "        \"criterion_id\": bundle.get(\"criterion_id\"),\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": REL, \"content\": CONTENT},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", fake_author)

    # Fake llm-endpoint
    fake_llm = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", fake_llm)

    return cap_text


def test_ac_scenario_010_author_test_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_calls.log"
    cap_text = _build_fixture(repo_root, log_path)

    sentinel = _Sentinel()
    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=3, llm_backend=sentinel
    )

    assert log_path.is_file(), "fake author_test was never called"
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, "author_test called " + str(len(lines)) + " times"
    rec = json.loads(lines[0])

    assert rec["model"] == "m"
    assert rec["seed"] == 3
    assert Path(rec["repo_root"]).resolve() == repo_root.resolve()
    assert rec["backend_id"] == id(sentinel)
    assert rec["backend_marker"] == _Sentinel.hotdocs_sentinel

    bundle = rec["bundle"]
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
        assert idx != -1, "missing or out of order: " + repr(token) + " in " + repr(interface)
        positions.append(idx)
        start = idx + len(token)
    assert positions == sorted(positions)