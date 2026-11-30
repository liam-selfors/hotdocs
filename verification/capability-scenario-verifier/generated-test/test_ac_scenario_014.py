# hotdocs-criterion: sha256:775ef5895d73c4293a06461b212fbca5e181a520e258bca857451c3a259cf776
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


TEST_REL = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    # Component realizing P-X.
    write(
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
    write(
        repo_root / "specs" / "components" / "foo" / "interface" / "library.md",
        "FOO_IFACE",
    )
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # Glossary.
    write(repo_root / "specs" / "glossary.md", "GLOSS")

    # Capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given a foo\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    # Planted python kind adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author.
    log_path = str(repo_root / "calls.jsonl")
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "import json\n"
        "\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(bundle, default=str) + '\\n')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id') if isinstance(bundle, dict) else None,\n"
        "        'criterion_id': bundle.get('criterion_id') if isinstance(bundle, dict) else None,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': " + repr(TEST_REL) + ", 'content': " + repr(TEST_CONTENT) + "},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint (not expected to be used here).
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n",
    )


def read_calls(repo_root):
    path = repo_root / "calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def hex_for(bundle):
    keyed = {
        "criterion_text": bundle["criterion_text"],
        "requirement_text": bundle["requirement_text"],
        "interface": bundle["interface"],
        "glossary": bundle["glossary"],
        "testing": bundle["testing"],
    }
    payload = json.dumps(keyed, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("use_real_hash,expected_calls", [(True, 1), (False, 2)])
def test_committed_current_test_is_reused(tmp_path, use_real_hash, expected_calls):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    assert not (repo_root / "verification" / "capabilities" / "P-X").exists()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    calls = read_calls(repo_root)
    assert len(calls) == 1, calls
    bundle = calls[0]

    if use_real_hash:
        header = "# hotdocs-criterion: sha256:" + hex_for(bundle)
    else:
        header = "# hotdocs-criterion: sha256:0000"

    test_path = repo_root / TEST_REL
    write(test_path, header + "\n" + TEST_CONTENT)

    prov = repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"
    if prov.exists():
        os.remove(prov)
    assert not prov.exists()

    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")

    calls = read_calls(repo_root)
    assert len(calls) == expected_calls, calls