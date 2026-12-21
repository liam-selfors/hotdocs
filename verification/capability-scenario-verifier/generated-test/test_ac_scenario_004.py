# hotdocs-criterion: sha256:371f24c6672de8b9acd78acd7a93a95df42ae79c06bb5bd7e2887709356a2eba
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root):
    repo_root = Path(repo_root)

    # Planted python adapter.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Realizing component.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n    return 1\n",
    )

    # Capability with one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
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
        "Given a foo\n"
        "When it runs\n"
        "Then it returns 1\n"
        "```\n",
    )

    # Fake test-author and llm-endpoint modules (never expected to be needed
    # here, since test_author is injected directly).
    result_src = (
        "{\"model_call_error\": None, \"file\": {\"path\": "
        + repr(TEST_PATH)
        + ", \"content\": "
        + repr(TEST_CONTENT)
        + "}}"
    )
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    return " + result_src + "\n",
    )
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return repo_root


def _make_test_author(log_path):
    log_path = Path(log_path)

    def test_author(bundle):
        if isinstance(bundle, dict):
            keys = sorted(bundle.keys())
            sid = bundle.get("scenario_id")
        else:
            keys = sorted(vars(bundle).keys())
            sid = getattr(bundle, "scenario_id", None)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"keys": keys, "scenario_id": sid}) + "\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        }

    return test_author


def _read_log(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _scenario_entry(report, scenario_id):
    cap = field(report, CAP_ID)
    for entry in field(cap, "scenarios"):
        if field(entry, "id") == scenario_id:
            return entry
    raise AssertionError("scenario " + scenario_id + " not in report")


def test_second_call_is_not_short_circuited(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")
    log_path = tmp_path / "author.log"
    author = _make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )
    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )

    calls = [c for c in _read_log(log_path) if c["scenario_id"] == SCENARIO_ID]
    assert len(calls) == 2


def test_bundle_keys_are_exact(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")
    log_path = tmp_path / "author.log"
    author = _make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )

    calls = _read_log(log_path)
    assert len(calls) >= 1
    for call in calls:
        assert set(call["keys"]) == {
            "capability_id", "scenario_id", "covers", "kind", "gherkin", "file",
        }


def test_no_test_author_fails_generated_test_scenario(tmp_path):
    repo_root = _build_repo(tmp_path / "repo")

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )

    entry = _scenario_entry(report, SCENARIO_ID)
    assert field(entry, "result") == "fail"