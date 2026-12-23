# hotdocs-criterion: sha256:ee742cd74039decd8cfbea6602d236cc53764e991936d37e59d54dd72a97ba0a
import json
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing\nWhen it runs\nThen it works"

KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


class _SentinelBackend:
    def __repr__(self):
        return "<llm-backend-sentinel>"

    def __call__(self, prompt, model, **params):
        return {"text": "", "model": model, "backend": "sentinel", "model_call_error": None}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, iface_text):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
    _write(repo_root / "gen" / slug / (slug + ".py"), "VALUE = 1\n")


def _build_fixture(repo_root, log_path):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    _component(repo_root, "foo", "FOO_IFACE")
    _component(repo_root, "bar", "BAR_IFACE")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    capability_text = (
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
        + GHERKIN + "\n"
        "```\n"
    )
    _write(repo_root / "specs" / "product" / "x.md", capability_text)

    fake_result = {
        "model_call_error": None,
        "file": {
            "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
            "content": "def test_x():\n    assert True\n",
        },
    }
    author_src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(fake_result) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        \"bundle\": bundle,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"repo_root\": str(repo_root),\n"
        "        \"backend_id\": id(llm_backend),\n"
        "        \"backend_repr\": repr(llm_backend),\n"
        "    }\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(record, default=str) + \"\\n\")\n"
        "    return {\n"
        "        \"model_call_error\": RESULT[\"model_call_error\"],\n"
        "        \"file\": dict(RESULT[\"file\"]),\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)
    return capability_text


def test_ac_scenario_010_author_test_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_calls.log"
    capability_text = _build_fixture(repo_root, log_path)

    sentinel = _SentinelBackend()
    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=3, llm_backend=sentinel
    )

    assert log_path.is_file(), "author_test was never called"
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, lines
    call = json.loads(lines[0])

    assert call["model"] == "m"
    assert call["seed"] == 3
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["backend_id"] == id(sentinel)
    assert call["backend_repr"] == "<llm-backend-sentinel>"

    bundle = call["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] in ("P-X", ["P-X"])
    assert bundle["criterion_text"].strip() == GHERKIN
    assert capability_text.strip() in bundle["requirement_text"]
    assert bundle["glossary"] == "GLOSS"
    assert bundle["dependency_interfaces"] == {}
    assert bundle["module_names"] == ["bar", "foo"]

    interface = bundle["interface"]
    pos = 0
    for piece in ("## comp-bar", "BAR_IFACE", "## comp-foo", "FOO_IFACE"):
        idx = interface.find(piece, pos)
        assert idx >= 0, (piece, interface)
        pos = idx + len(piece)