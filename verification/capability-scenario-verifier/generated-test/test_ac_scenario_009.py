# hotdocs-criterion: sha256:7e8128138f6eabb911269f8107359d311699a1de29987e7124288c404c09b639
import shutil
import sys
from pathlib import Path

import capability_scenario_verifier


COMPILED_REL = Path("verification") / "capabilities" / "P-X" / "compiled"
COMPILED_FILE = COMPILED_REL / "test_cs_x_001.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability(report, pid):
    try:
        return report[pid]
    except (TypeError, KeyError):
        return getattr(report, pid)


def scenario_entry(report, sid):
    cap = capability(report, "P-X")
    for entry in field(cap, "scenarios"):
        if field(entry, "id") == sid:
            return entry
    raise AssertionError("no scenario " + repr(sid) + " in report " + repr(report))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_python_adapter(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )


def plant_fake_test_author(repo_root):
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
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )


def plant_fake_llm_endpoint(repo_root):
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def plant_fake_compiler(repo_root, result, log_path):
    write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "class ParsedCriterion:\n"
        "    def __init__(self, criterion_id=None, covers=None, kind=None, gherkin=None, file=None):\n"
        "        self.criterion_id = criterion_id\n"
        "        self.covers = covers\n"
        "        self.kind = kind\n"
        "        self.gherkin = gherkin\n"
        "        self.file = file\n"
        "\n"
        "\n"
        "GATE_VERSION = \"criterion-compiler@1.0.0\"\n"
        "\n"
        "\n"
        "def compile_criterion(parsed, surface=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(str(parsed.criterion_id) + \"\\n\")\n"
        "    return dict(" + repr(result) + ")\n",
    )


def plant_real_compiler(repo_root):
    live = (
        Path(capability_scenario_verifier.__file__).resolve().parents[1] / "llm-endpoint"
    ).resolve().parents[1]
    src = live / "pipeline" / "criterion-compiler"
    assert src.is_dir(), "real criterion-compiler not found at " + repr(str(src))
    shutil.copytree(
        src,
        repo_root / "pipeline" / "criterion-compiler",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


def build_repo(repo_root, gherkin):
    repo_root.mkdir(parents=True, exist_ok=True)
    plant_python_adapter(repo_root)
    plant_fake_test_author(repo_root)
    plant_fake_llm_endpoint(repo_root)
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
    write(repo_root / "gen" / "foo" / "foo.py", "def run():\n    return 1\n")
    write(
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
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        + gherkin
        + "\n```\n",
    )


def run(repo_root):
    return capability_scenario_verifier.run_capability_scenarios(["comp-foo"], repo_root)


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def test_compiled_source_written_run_and_passes(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "compiler.log"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    source = "def test_x():\n    assert True\n"
    plant_fake_compiler(repo_root, {"status": "compiled", "source": source}, log_path)

    report = run(repo_root)

    assert read_log(log_path), "fake compile_criterion was never called"
    written = repo_root / COMPILED_FILE
    assert written.is_file(), "compiled test not written at " + str(COMPILED_FILE)
    assert source in written.read_text(encoding="utf-8")
    entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "pass"


def test_compiled_failing_source_written_and_fails(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "compiler.log"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    source = "def test_x():\n    assert False\n"
    plant_fake_compiler(repo_root, {"status": "compiled", "source": source}, log_path)

    report = run(repo_root)

    assert read_log(log_path), "fake compile_criterion was never called"
    written = repo_root / COMPILED_FILE
    assert written.is_file(), "compiled test not written at " + str(COMPILED_FILE)
    entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail"


def test_compile_error_fails_and_writes_nothing(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "compiler.log"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    plant_fake_compiler(repo_root, {"status": "error", "message": "bad step"}, log_path)

    report = run(repo_root)

    assert read_log(log_path), "fake compile_criterion was never called"
    entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail"
    compiled_dir = repo_root / COMPILED_REL
    files = [p for p in compiled_dir.rglob("*") if p.is_file()] if compiled_dir.exists() else []
    assert files == [], "files written despite compile error: " + repr([str(p) for p in files])


def test_real_compiler_compiling_alone_is_not_a_pass(tmp_path):
    repo_root = tmp_path / "repo"
    build_repo(repo_root, "Given a x is 1\nThen x equals 1")
    plant_real_compiler(repo_root)

    report = run(repo_root)

    entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "result") == "fail"
    assert field(entry, "result") != "pass"