# hotdocs-criterion: sha256:05e45248447568d544f3126c2159b956e25b89f4f417cd284609f9c0df1972b8
import sys
from pathlib import Path

import pytest

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
DEFAULT_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, capability_id):
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path, with_foo_mod=False):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Planted python adapter (test spec).
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # Fake test-author module (unused when test_author is injected, but supplied per fixtures).
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(DEFAULT_PATH) + ",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint module.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # Realizing component.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    if with_foo_mod:
        write(
            repo_root / "gen" / "foo" / "foo_mod.py",
            "def value():\n    return 7\n",
        )
    else:
        write(repo_root / "gen" / "foo" / "foo_mod.py", "def value():\n    return 1\n")

    # Capability.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "Given a foo value\n"
        "When it is read\n"
        "Then it is checked\n"
        "```\n",
    )
    return repo_root


def make_author(log_path, file_value, model_call_error=None):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "component_id": "comp-foo",
            "criterion_id": SCENARIO_ID,
            "model": "m",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "file": file_value,
            "model_call_error": model_call_error,
            "repair_attempts": 0,
            "probe_findings": [],
        }

    return test_author


def run(repo_root, test_author):
    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=test_author
    )
    entry = capability_entry(report, CAPABILITY_ID)
    scenarios = field(entry, "scenarios")
    matching = [s for s in scenarios if field(s, "id") == SCENARIO_ID]
    assert len(matching) == 1, scenarios
    return entry, matching[0]


def test_failing_test_is_fail_and_written(tmp_path):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "author.log"
    content = "def test_x():\n    assert False\n"
    author = make_author(log, {"path": DEFAULT_PATH, "content": content})

    entry, scenario = run(repo_root, author)

    assert log.read_text(encoding="utf-8").count("called") >= 1
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    written = repo_root / DEFAULT_PATH
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("variant", ["dotdot", "absolute", "notverification"])
def test_bad_path_is_fail_and_nothing_written(tmp_path, variant):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "author.log"
    if variant == "dotdot":
        returned = "../escape.py"
        target = (repo_root / "..").resolve() / "escape.py"
    elif variant == "absolute":
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        target = elsewhere / "escape.py"
        returned = str(target)
    else:
        returned = "notverification/x.py"
        target = repo_root / "notverification" / "x.py"
    assert not target.exists()

    author = make_author(
        log, {"path": returned, "content": "def test_x():\n    assert True\n"}
    )
    entry, scenario = run(repo_root, author)

    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"
    assert not target.exists()


@pytest.mark.parametrize("variant", ["model_call_error", "no_file"])
def test_model_call_error_or_no_file_is_fail(tmp_path, variant):
    repo_root = build_repo(tmp_path)
    log = tmp_path / "author.log"
    if variant == "model_call_error":
        author = make_author(
            log, None, {"category": "network", "message": "connection refused"}
        )
    else:
        author = make_author(log, None, None)

    entry, scenario = run(repo_root, author)

    assert log.read_text(encoding="utf-8").count("called") >= 1
    assert field(scenario, "result") == "fail"
    assert field(entry, "overall") == "fail"


def test_component_code_dir_on_pythonpath_passes(tmp_path):
    repo_root = build_repo(tmp_path, with_foo_mod=True)
    log = tmp_path / "author.log"
    content = (
        "import foo_mod\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert foo_mod.value() == 7\n"
    )
    author = make_author(log, {"path": DEFAULT_PATH, "content": content})

    entry, scenario = run(repo_root, author)

    assert field(scenario, "result") == "pass"
    assert field(entry, "overall") == "pass"
    assert (repo_root / DEFAULT_PATH).is_file()