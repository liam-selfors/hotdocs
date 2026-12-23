# hotdocs-criterion: sha256:47605e26108b15a812195016da07fda7483cffa2ef31890f6c1c60b5a447c98d
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(entry):
    if isinstance(entry, dict):
        return dict(entry)
    if hasattr(entry, "to_dict"):
        return entry.to_dict()
    return dict(vars(entry))


def sha256_of_bytes(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "`" * 3

CRITERION_ID = "AC-QUX-001"

BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given the qux module\nWhen it is imported\nThen it imports cleanly",
    "requirement_text": "R-QUX-001 The qux module MUST import cleanly.",
    "interface": "Qux has no callables.",
    "glossary": "Qux glossary.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}

HEADER_KEYS = ("criterion_text", "requirement_text", "interface", "glossary", "testing")

FAKE_ADAPTER_SOURCE = '''from pathlib import Path

KIND = "fake"


def layout_errors(*args, **kwargs):
    return []


def surface(*args, **kwargs):
    return {"names": []}


def guidance():
    return {"generator": "Fake generator text.", "test_author": "Fake test text."}


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"fake": "1.0"}, "lockfile_sha256": None}


def asset_runner(asset_file):
    def run(entry, args):
        for line in Path(asset_file).read_text().splitlines():
            if line.startswith(entry + "="):
                return int(line[len(entry) + 1:])
        raise KeyError(entry)
    return run


def strength_sites(asset_file):
    return [{"description": "1: a"}, {"description": "2: b"}]


def apply_site(asset_file, site):
    path = Path(asset_file)
    lines = path.read_text().splitlines()
    index = int(site["description"].split(":")[0]) - 1
    key, value = lines[index].split("=", 1)
    lines[index] = key + "=" + str(int(value) + 1)
    path.write_text("\\n".join(lines) + "\\n")
'''

PROBE_SOURCE = '''class _ProbeReport:
    def __init__(self):
        self.ok = True
        self.findings = []

    def to_dict(self):
        return {"ok": self.ok, "findings": list(self.findings)}


def probe(test_source, criterion_bundle, module_name, **kwargs):
    return _ProbeReport()
'''

PASSING_TEST_BODY = "def test_qux_passes():\n    assert 1 + 1 == 2\n"


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in HEADER_KEYS},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_fixture(repo_root, with_assets):
    comp = repo_root / "specs" / "components" / "qux"
    lines = [
        "---",
        "id: comp-qux",
        "title: Qux",
        "status: draft",
        "owners: [qux-team]",
        "depends_on: []",
        "realizes: [P-QUX]",
    ]
    if with_assets:
        lines.append("assets: [fake:data/table.txt]")
    lines += ["---", "", "# Qux", "", "## Purpose", "", "A fixture component.", ""]
    write(comp / "component.md", "\n".join(lines))

    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — The qux module MUST import cleanly.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
        + FENCE + "gherkin\n"
        + "Given the qux module\nWhen it is imported\nThen it imports cleanly\n"
        + FENCE + "\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nQux has no callables.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")

    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [qux-team]\n---\n\n"
        "# Qux capability\n\nA fixture capability.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nQux glossary.\n")

    write(repo_root / "gen" / "qux" / "qux.py", "")
    if with_assets:
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
        write(
            repo_root / "specs" / "architecture" / "asset-kind-fake.md",
            "# Asset kind: fake\n\nA fake asset kind for tests.\n",
        )
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_ADAPTER_SOURCE)

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(BUNDLE) + "\n\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(BUNDLE)\n",
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + PASSING_TEST_BODY,
    )


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "ignored.py", "content": PASSING_TEST_BODY},
        }
    return test_author


def python_entry(repo_root):
    gen = next(p for p in Path(verifier_orchestrator.__file__).resolve().parents if p.name == "gen")
    adapter_path = gen / "kind-python" / "kind_python.py"
    module = load_module(adapter_path, "kind_python_ac_verify_031_" + str(abs(hash(str(repo_root)))))
    versions = module.provision(repo_root)["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of_bytes(adapter_path.read_bytes()),
        "versions": versions,
        "lockfile_sha256": None,
    }


def run_verify(repo_root, tmp_path):
    log = tmp_path / "test_author.log"
    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, judge=None, test_author=make_test_author(log)
    )
    return [as_plain(e) for e in field(report, "assets")]


def test_assets_report_includes_python_then_fake(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=True)

    expected_fake = {
        "kind": "fake",
        "path": "data/table.txt",
        "definition_sha256": sha256_of_bytes(
            (repo_root / "specs" / "architecture" / "asset-kind-fake.md").read_bytes()
        ),
        "adapter_sha256": sha256_of_bytes(
            (repo_root / "gen" / "kind-fake" / "kind_fake.py").read_bytes()
        ),
        "versions": {"fake": "1.0"},
        "lockfile_sha256": None,
    }

    assets = run_verify(repo_root, tmp_path)
    assert assets == [python_entry(repo_root), expected_fake]


def test_assets_report_is_python_only_without_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root, with_assets=False)

    assets = run_verify(repo_root, tmp_path)
    assert assets == [python_entry(repo_root)]