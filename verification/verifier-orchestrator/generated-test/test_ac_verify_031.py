# hotdocs-criterion: sha256:fec001f469c1faa98701a3453afc822cac0cf524552680f20634a56cd78bf1ed
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tool_gen():
    return next(
        p for p in Path(verifier_orchestrator.__file__).resolve().parents
        if p.name == "gen"
    )


BUNDLE = {
    "component_id": "comp-qux",
    "criterion_id": "AC-QUX-001",
    "covers": "R-QUX-001",
    "criterion_text": "Given the table\nWhen it is read\nThen a is 1",
    "requirement_text": "R-QUX-001 The table MUST hold a.",
    "interface": "# Library\n\nNothing callable.",
    "glossary": "# Glossary",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}

TEST_BODY = "def test_qux_passes():\n    assert True\n"


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ASSEMBLER_SOURCE = (
    "BUNDLE = " + repr(BUNDLE) + "\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    return dict(BUNDLE)\n"
)

PROBE_SOURCE = (
    "class _Report:\n"
    "    def __init__(self):\n"
    "        self.ok = True\n"
    "        self.findings = []\n"
    "\n"
    "    def to_dict(self):\n"
    "        return {'ok': True, 'findings': []}\n"
    "\n"
    "\n"
    "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
    "    return _Report()\n"
)

FAKE_KIND_SOURCE = (
    "from pathlib import Path\n"
    "\n"
    "KIND = 'fake'\n"
    "\n"
    "\n"
    "def layout_errors(*args, **kwargs):\n"
    "    return []\n"
    "\n"
    "\n"
    "def surface(*args, **kwargs):\n"
    "    return {'names': []}\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': 'Fake generator text.', 'test_author': 'Fake test text.'}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'fake': '1.0'}, 'lockfile_sha256': None}\n"
    "\n"
    "\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        for line in Path(asset_file).read_text().splitlines():\n"
    "            if line.startswith(entry + '='):\n"
    "                return int(line[len(entry) + 1:])\n"
    "        raise KeyError(entry)\n"
    "    return run\n"
    "\n"
    "\n"
    "def strength_sites(asset_file):\n"
    "    return [{'description': '1: a'}, {'description': '2: b'}]\n"
    "\n"
    "\n"
    "def apply_site(asset_file, site):\n"
    "    path = Path(asset_file)\n"
    "    lines = path.read_text().splitlines()\n"
    "    index = int(site['description'].split(':')[0]) - 1\n"
    "    key, value = lines[index].split('=')\n"
    "    lines[index] = key + '=' + str(int(value) + 1)\n"
    "    path.write_text('\\n'.join(lines) + '\\n')\n"
)


def build_fixture(repo_root, with_assets, log_path):
    frontmatter = (
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
    )
    if with_assets:
        frontmatter += "assets: [fake:data/table.txt]\n"
    frontmatter += "---\n"
    comp = repo_root / "specs" / "components" / "qux"
    write(comp / "component.md", frontmatter + "\n# Qux\n\n## Purpose\n\nHolds a table.\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(comp / "requirements" / "R-QUX-001.md",
          "# R-QUX-001\n\n**R-QUX-001** — The table MUST hold a.\n")
    write(comp / "interface" / "library.md", "# Library\n\nNothing callable.\n")
    write(comp / "acceptance" / "AC-QUX-001.md",
          "# AC-QUX-001\n\nCovers: R-QUX-001\nKind: generated-test\n\n"
          "```gherkin\nGiven the table\nWhen it is read\nThen a is 1\n```\n")
    write(repo_root / "specs" / "product" / "P-QUX.md",
          "---\nid: P-QUX\ntitle: Qux capability\nstatus: draft\nowners: [qux-team]\n---\n\n"
          "# P-QUX\n\nQux exists.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(repo_root / "gen" / "test-probe" / "test_probe.py", PROBE_SOURCE)

    if with_assets:
        write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
        write(repo_root / "specs" / "architecture" / "asset-kind-fake.md",
              "# Asset kind fake\n\nA fake kind for tests.\n")
        write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_KIND_SOURCE)

    write(repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
          header_line() + "\n" + TEST_BODY)

    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {"path": "test_ac_qux_001.py", "content": TEST_BODY},
        }

    return test_author


def python_entry(repo_root):
    adapter = tool_gen() / "kind-python" / "kind_python.py"
    module = load_module(adapter, "kind_python_for_ac_verify_031")
    versions = module.provision(repo_root)["versions"]
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(adapter),
        "versions": versions,
        "lockfile_sha256": None,
    }


def as_plain(entries):
    out = []
    for entry in entries:
        if isinstance(entry, dict):
            out.append(dict(entry))
        elif hasattr(entry, "to_dict"):
            out.append(entry.to_dict())
        else:
            out.append(dict(vars(entry)))
    return out


def test_declared_fake_asset_is_reported_after_python(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    test_author = build_fixture(repo_root, True, log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)

    p = python_entry(repo_root)
    d = sha_of(repo_root / "specs" / "architecture" / "asset-kind-fake.md")
    a = sha_of(repo_root / "gen" / "kind-fake" / "kind_fake.py")
    expected = [
        p,
        {
            "kind": "fake",
            "path": "data/table.txt",
            "definition_sha256": d,
            "adapter_sha256": a,
            "versions": {"fake": "1.0"},
            "lockfile_sha256": None,
        },
    ]
    assets = as_plain(field(report, "assets"))
    assert assets == expected, repr(report)


def test_no_declared_assets_reports_only_python(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author.log"
    test_author = build_fixture(repo_root, False, log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=test_author)

    p = python_entry(repo_root)
    assets = as_plain(field(report, "assets"))
    assert assets == [p], repr(report)