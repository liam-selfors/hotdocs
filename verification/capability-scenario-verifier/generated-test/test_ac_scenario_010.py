# hotdocs-criterion: sha256:b73857e2b0071fff7259dd05bacd1e14f818a4221ef82a33900bc03a367600a1
import json
import sys
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing exists\nWhen it is used\nThen it works\n"

CAPABILITY_TEXT = (
    "---\n"
    "id: P-X\n"
    "title: Capability X\n"
    "status: draft\n"
    "owners: [team]\n"
    "---\n"
    "\n"
    "# P-X\n"
    "\n"
    "Capability X lets a user do the thing.\n"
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

KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


class _SentinelBackend:
    def __repr__(self):
        return "SENTINEL-BACKEND-AC-SCENARIO-010"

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
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# comp-" + slug + "\n"
        "\n"
        "A component.\n",
    )
    _write(repo_root / "specs" / "components" / slug / "interface" / "library.md", iface_text)
    _write(repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"), "VALUE = 1\n")


def _fake_test_author(log_path):
    result = {
        "model_call_error": None,
        "file": {
            "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
            "content": "def test_x():\n    assert True\n",
        },
    }
    return (
        "import json\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"repo_root\": None if repo_root is None else str(repo_root),\n"
        "        \"backend_repr\": repr(llm_backend),\n"
        "        \"bundle\": bundle,\n"
        "    }\n"
        "    with open(" + repr(str(log_path)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(record, default=str) + \"\\n\")\n"
        "    return " + repr(result) + "\n"
    )


def _fake_llm_endpoint():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n"
    )


def test_ac_scenario_010_author_test_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_calls.log"

    _component(repo_root, "foo", "FOO_IFACE")
    _component(repo_root, "bar", "BAR_IFACE")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")
    _write(repo_root / "specs" / "product" / "x.md", CAPABILITY_TEXT)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)
    _write(repo_root / "gen" / "test-author" / "test_author.py", _fake_test_author(log_path))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _fake_llm_endpoint())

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
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["backend_repr"] == repr(sentinel)

    bundle = call["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] == "P-X"
    assert bundle["criterion_text"].strip() == GHERKIN.strip()
    assert CAPABILITY_TEXT.strip() in bundle["requirement_text"]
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