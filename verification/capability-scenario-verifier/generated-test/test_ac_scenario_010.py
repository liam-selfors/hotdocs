# hotdocs-criterion: sha256:989c18c7722ebe45d3c6d797c3e3990f63d60106b62d4e3763c0bedadd2843a4
import json
import os
import sys
from pathlib import Path

import capability_scenario_verifier


GHERKIN = "Given a thing exists\nWhen it is used\nThen it works"


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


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


def _write_component(repo_root, slug, iface_text):
    _write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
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
        repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"),
        "def ping():\n    return " + repr(slug) + "\n",
    )


def _write_fake_test_author(repo_root, log_path):
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    record = {\n"
        "        \"bundle\": bundle,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"repo_root\": None if repo_root is None else str(repo_root),\n"
        "        \"llm_backend_id\": id(llm_backend),\n"
        "        \"llm_backend_is_none\": llm_backend is None,\n"
        "    }\n"
        "    with open(LOG_PATH, \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(json.dumps(record, default=str) + \"\\n\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\") if isinstance(bundle, dict) else None,\n"
        "        \"criterion_id\": bundle.get(\"criterion_id\") if isinstance(bundle, dict) else None,\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"model_call_error\": None,\n"
        "        \"file\": {\n"
        "            \"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "            \"content\": \"def test_x():\\n    assert True\\n\",\n"
        "        },\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", source)


def _write_fake_llm_endpoint(repo_root):
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _sentinel_backend(prompt, model, **params):
    return {"text": "", "model": model, "backend": "sentinel", "model_call_error": None}


def test_ac_scenario_010_author_test_receives_capability_bundle(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_calls.log"

    _plant_python_adapter(repo_root)
    _write_component(repo_root, "foo", "FOO_IFACE")
    _write_component(repo_root, "bar", "BAR_IFACE")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")

    capability_text = (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
    _write(repo_root / "specs" / "product" / "x.md", capability_text)

    _write_fake_test_author(repo_root, log_path)
    _write_fake_llm_endpoint(repo_root)

    sentinel = _sentinel_backend

    capability_scenario_verifier.run_capability_gates(
        "P-X", repo_root, "m", seed=3, llm_backend=sentinel
    )

    assert log_path.is_file(), "fake author_test was never called"
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, "author_test called " + str(len(lines)) + " times"
    record = json.loads(lines[0])

    assert record["model"] == "m"
    assert record["seed"] == 3
    assert record["repo_root"] is not None
    assert Path(record["repo_root"]).resolve() == repo_root.resolve()
    assert record["llm_backend_is_none"] is False
    assert record["llm_backend_id"] == id(sentinel)

    bundle = record["bundle"]
    assert bundle["component_id"] == "capabilities/P-X"
    assert bundle["criterion_id"] == "CS-X-001"
    assert bundle["covers"] == "P-X"
    assert bundle["criterion_text"].strip() == GHERKIN
    assert capability_text.strip() in bundle["requirement_text"]
    assert bundle["glossary"] == "GLOSS"
    assert bundle["dependency_interfaces"] == {}
    assert bundle["module_names"] == ["bar", "foo"]

    interface = bundle["interface"]
    positions = []
    for needle in ("## comp-bar", "BAR_IFACE", "## comp-foo", "FOO_IFACE"):
        idx = interface.find(needle, positions[-1] + 1 if positions else 0)
        assert idx != -1, repr(needle) + " not found in order in interface: " + repr(interface)
        positions.append(idx)
    assert positions == sorted(positions)