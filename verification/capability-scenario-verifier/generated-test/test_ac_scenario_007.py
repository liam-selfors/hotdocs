# hotdocs-criterion: sha256:be78eabbf81649e64e710476d9fc10940b958eeda267e718717537c98c0192c2
import json
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAP_ID = "P-WIDGET"
SCENARIO_ID = "CS-WIDGET-001"
GEN_TEST_REL = "verification/capabilities/P-WIDGET/generated-test/test_cs_widget_001.py"
MODEL = "fake-model"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _kind_python_source(versions):
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": "
        + repr(versions)
        + ", \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def _fake_backend(prompt, model, **params):
    return {"text": "PASS", "model": model, "backend": "fake", "model_call_error": None}


def _build_repo(root):
    root = Path(root)
    author_log = root / "author_calls.log"
    ran_log = root / "scenario_runs.log"

    # Planted python adapter.
    _write(root / "gen" / "kind-python" / "kind_python.py", _kind_python_source({}))

    # Realizing component.
    _write(
        root / "specs" / "components" / "widget" / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-WIDGET]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Widget\n",
    )
    _write(root / "gen" / "widget" / "widget.py", "x = 1\n")
    _write(root / "gen" / "widget" / "helpers" / "util.py", "y = 2\n")

    # Non-realizing component.
    _write(
        root / "specs" / "components" / "other" / "component.md",
        "---\n"
        "id: comp-other\n"
        "title: Other\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: []\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Other\n",
    )
    _write(root / "gen" / "other" / "other.py", "z = 3\n")

    # Capability.
    _write(
        root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "### CS-WIDGET-001\n"
        "\n"
        "Covers: P-WIDGET\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )

    # The generated scenario test records each time it actually runs.
    gen_test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(ran_log)) + ", 'a') as f:\n"
        "        f.write('ran\\n')\n"
        "    assert True\n"
    )

    # Fake test-author.
    _write(
        root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(author_log)) + "\n"
        "REL = " + repr(GEN_TEST_REL) + "\n"
        "CONTENT = " + repr(gen_test_content) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle['criterion_id'] if isinstance(bundle, dict) else getattr(bundle, 'criterion_id')\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(cid) + '\\n')\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / REL\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(CONTENT)\n"
        "    return {\n"
        "        'component_id': None,\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': REL, 'content': CONTENT},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    _write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )

    return author_log, ran_log


def _record_path(root):
    return Path(root) / "verification" / "capabilities" / CAP_ID / ".provenance.json"


def _count_lines(path):
    path = Path(path)
    if not path.exists():
        return 0
    return len([l for l in path.read_text().splitlines() if l.strip()])


def _check(root):
    return capability_scenario_verifier.check_capability_provenance(CAP_ID, Path(root))


@pytest.fixture
def hit_repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    author_log, ran_log = _build_repo(root)

    capability_scenario_verifier.run_capability_gates(
        CAP_ID, root, model=MODEL, seed=0, llm_backend=_fake_backend
    )
    assert _record_path(root).is_file(), "run_capability_gates wrote no record"

    result = _check(root)
    assert field(result, "hit") is True, "precondition: committed record should be a hit"

    return {"root": root, "author_log": author_log, "ran_log": ran_log}


def test_code_byte_change_in_realizing_component_misses(hit_repo):
    root = hit_repo["root"]
    code = root / "gen" / "widget" / "widget.py"
    original = code.read_bytes()
    assert original == b"x = 1\n"
    code.write_bytes(b"x = 2\n")  # exactly one byte differs

    result = _check(root)
    assert field(result, "hit") is False


def test_nested_code_byte_change_in_realizing_component_misses(hit_repo):
    root = hit_repo["root"]
    code = root / "gen" / "widget" / "helpers" / "util.py"
    assert code.read_bytes() == b"y = 2\n"
    code.write_bytes(b"y = 3\n")

    result = _check(root)
    assert field(result, "hit") is False


def test_capability_product_spec_change_misses(hit_repo):
    root = hit_repo["root"]
    spec = root / "specs" / "product" / "widget.md"
    spec.write_text(spec.read_text() + "\n")

    result = _check(root)
    assert field(result, "hit") is False


def test_python_adapter_versions_change_misses(hit_repo):
    root = hit_repo["root"]
    _write(
        root / "gen" / "kind-python" / "kind_python.py",
        _kind_python_source({"python": "3.14.7"}),
    )

    result = _check(root)
    assert field(result, "hit") is False


def test_non_realizing_change_and_pycache_still_hit(hit_repo):
    root = hit_repo["root"]

    other = root / "gen" / "other" / "other.py"
    other.write_bytes(b"z = 4\n")
    result = _check(root)
    assert field(result, "hit") is True

    pycache = root / "gen" / "widget" / "__pycache__"
    pycache.mkdir(parents=True, exist_ok=True)
    (pycache / "widget.cpython-314.pyc").write_bytes(b"\x00\x01fake-bytecode")
    result = _check(root)
    assert field(result, "hit") is True


def test_run_capability_gates_after_change_reruns_and_rehashes(hit_repo):
    root = hit_repo["root"]
    ran_log = hit_repo["ran_log"]

    before_record = json.loads(_record_path(root).read_text())
    before_hash = before_record["content_hash"]
    runs_before = _count_lines(ran_log)

    code = root / "gen" / "widget" / "widget.py"
    code.write_bytes(b"x = 2\n")

    result = capability_scenario_verifier.run_capability_gates(
        CAP_ID, root, model=MODEL, seed=0, llm_backend=_fake_backend
    )

    # The scenarios were re-run.
    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    assert CAP_ID in report
    assert _count_lines(ran_log) > runs_before, "scenario test was not re-run"

    # The record now holds a different content_hash.
    after_record = json.loads(_record_path(root).read_text())
    after_hash = after_record["content_hash"]
    assert isinstance(after_hash, str) and after_hash.startswith("sha256:")
    assert after_hash != before_hash