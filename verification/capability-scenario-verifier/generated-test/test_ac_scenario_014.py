# hotdocs-criterion: sha256:9a2e523ff4e78b72271a03343878ce307d2ccdb1ef0cde0bbe704762b120310e
import hashlib
import json
from pathlib import Path

import pytest

import capability_scenario_verifier


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_BODY = "def test_x():\n    assert True\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_test_author_src(calls_path):
    return (
        "import json\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(calls_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(bundle, default=str) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
        "        'criterion_id': bundle.get('criterion_id') if isinstance(bundle, dict) else None,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(TEST_PATH) + ", 'content': " + repr(TEST_BODY) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


FAKE_LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'fake', 'model_call_error': None}\n"
)


def _build_fixture(repo_root):
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(repo_root / "specs" / "components" / "foo" / "interface" / "library.md", "FOO_IFACE")
    _write(repo_root / "gen" / "foo" / "foo.py", "def hello():\n    return 1\n")
    _write(repo_root / "specs" / "glossary.md", "GLOSS")
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given a foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )
    calls_path = repo_root / "calls.jsonl"
    _write(repo_root / "gen" / "test-author" / "test_author.py", _fake_test_author_src(calls_path))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SRC)
    return calls_path


def _read_calls(calls_path):
    if not calls_path.exists():
        return []
    return [json.loads(line) for line in calls_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _criterion_hex(bundle):
    keyed = {
        "criterion_text": bundle["criterion_text"],
        "requirement_text": bundle["requirement_text"],
        "interface": bundle["interface"],
        "glossary": bundle["glossary"],
        "testing": bundle["testing"],
    }
    payload = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("current, expected_calls", [(True, 1), (False, 2)])
def test_ac_scenario_014_reuses_current_committed_test(tmp_path, current, expected_calls):
    repo_root = tmp_path
    calls_path = _build_fixture(repo_root)

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    calls = _read_calls(calls_path)
    assert len(calls) == 1
    bundle = calls[0]

    if current:
        header = "# hotdocs-criterion: sha256:" + _criterion_hex(bundle)
    else:
        header = "# hotdocs-criterion: sha256:0000"

    test_file = repo_root / TEST_PATH
    _write(test_file, header + "\n" + TEST_BODY)

    provenance = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    if provenance.exists():
        provenance.unlink()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    assert len(_read_calls(calls_path)) == expected_calls