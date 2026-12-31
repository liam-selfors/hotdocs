# hotdocs-criterion: sha256:8910e50c011d1f47e7775eb78d27d57f42b0169cc7271476ab72efc47eb559a5
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"

BUNDLE = {
    "component_id": COMPONENT_ID,
    "criterion_id": CRITERION_ID,
    "covers": "R-QUX-001",
    "criterion_text": "Given the table asset\nWhen its runner is called\nThen it reads b as 2",
    "requirement_text": "R-QUX-001: qux ships the table asset data/table.txt.",
    "interface": "Qux ships a table asset and no library functions.",
    "glossary": "Qux glossary.",
    "dependency_interfaces": {},
    "testing": "",
    "fixtures": {},
}

TEST_BODY = (
    "import pytest\n"
    "\n"
    "\n"
    "def test_table_asset(asset_runner):\n"
    "    assert asset_runner(\"data/table.txt\")(\"b\", []) == 2\n"
    "    with pytest.raises(KeyError):\n"
    "        asset_runner(\"data/other.txt\")\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header_line():
    payload = json.dumps(
        {k: BUNDLE[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def kind_fake_source():
    return (
        "from pathlib import Path\n"
        "\n"
        "KIND = \"fake\"\n"
        "\n"
        "\n"
        "def layout_errors(*args, **kwargs):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(*args, **kwargs):\n"
        "    return {\"names\": []}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {\"generator\": \"Fake generator text.\", \"test_author\": \"Fake test text.\"}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"fake\": \"1.0\"}, \"lockfile_sha256\": None}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        for line in Path(asset_file).read_text().splitlines():\n"
        "            if line.startswith(entry + \"=\"):\n"
        "                return int(line[len(entry) + 1:])\n"
        "        raise KeyError(entry)\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return [{\"description\": \"1: a\"}, {\"description\": \"2: b\"}]\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    index = int(site[\"description\"].split(\":\")[0]) - 1\n"
        "    path = Path(asset_file)\n"
        "    lines = path.read_text().splitlines()\n"
        "    key, value = lines[index].split(\"=\", 1)\n"
        "    lines[index] = key + \"=\" + str(int(value) + 1)\n"
        "    path.write_text(\"\\n\".join(lines) + \"\\n\")\n"
    )


def assembler_source():
    return (
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return dict(" + repr(BUNDLE) + ")\n"
    )


def probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\"ok\": self.ok, \"findings\": list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    if " + repr(log_path is not None) + ":\n"
        "        assets = kwargs.get(\"assets\", \"<missing>\")\n"
        "        if not isinstance(assets, str):\n"
        "            assets = list(assets)\n"
        "        with open(" + repr(str(log_path)) + ", \"a\", encoding=\"utf-8\") as handle:\n"
        "            handle.write(json.dumps({\"keys\": sorted(kwargs), \"assets\": assets}) + \"\\n\")\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, log_path=None):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "assets: [fake:data/table.txt]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux ships a table asset.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** — qux MUST ship the table asset `data/table.txt`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nQux ships a table asset and no library functions.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the table asset\n"
        "When its runner is called\n"
        "Then it reads b as 2\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "P-QUX.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux ships a table.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nQux glossary.\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nA fake kind.\n")

    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_source())
    write(repo_root / "gen" / SLUG / "qux.py", "")
    write(repo_root / "gen" / SLUG / "data" / "table.txt", "a=1\nb=2\n")
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))

    write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + TEST_BODY,
    )


def author_stand_in(bundle):
    return {
        "model": "fake-model",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "model_call_error": None,
        "file": {"path": "verification/qux/generated-test/test_ac_qux_001.py", "content": TEST_BODY},
    }


def criterion_entry(report):
    criteria = field(report, "criteria")
    matches = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matches) == 1, criteria
    return matches[0]


def test_asset_runner_criterion_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root, test_author=author_stand_in)

    entry = criterion_entry(report)
    assert field(entry, "result") == "pass", entry


def test_probe_receives_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "probe.log"
    build_fixture(repo_root, log_path=log_path)

    verifier_orchestrator.verify(COMPONENT_ID, repo_root, test_author=author_stand_in)

    assert log_path.is_file(), "test-probe stand-in was never called"
    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "test-probe stand-in was never called"
    for call in calls:
        assert call["assets"] == ["data/table.txt"], call