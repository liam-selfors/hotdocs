# hotdocs-criterion: sha256:618612fb458aaa3dcc4226ee1707cacd3dc05b659c7a589784a532ecf91873f8
import hashlib
import json
from pathlib import Path

import verifier_orchestrator


CRITERION_ID = "AC-QUX-001"

BUNDLE_TEXT = {
    "criterion_text": "Given the table\nWhen b is read\nThen it is 2",
    "requirement_text": "**R-QUX-001** - The table MUST map b to 2.",
    "interface": "# Library\n\nNo callables.",
    "glossary": "# Glossary",
    "testing": "",
}

CACHED_TEST_BODY = (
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


def header_line():
    payload = json.dumps(
        {k: BUNDLE_TEXT[k] for k in ("criterion_text", "requirement_text", "interface", "glossary", "testing")},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "# hotdocs-criterion: sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source():
    return (
        "BUNDLE_TEXT = " + repr(BUNDLE_TEXT) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        \"component_id\": component_id,\n"
        "        \"criterion_id\": criterion_id,\n"
        "        \"covers\": \"R-QUX-001\",\n"
        "        \"criterion_text\": BUNDLE_TEXT[\"criterion_text\"],\n"
        "        \"requirement_text\": BUNDLE_TEXT[\"requirement_text\"],\n"
        "        \"interface\": BUNDLE_TEXT[\"interface\"],\n"
        "        \"glossary\": BUNDLE_TEXT[\"glossary\"],\n"
        "        \"dependency_interfaces\": {},\n"
        "        \"testing\": BUNDLE_TEXT[\"testing\"],\n"
        "        \"fixtures\": {},\n"
        "    }\n"
    )


def probe_source(log_path):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\"ok\": self.ok, \"findings\": list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    record = {\n"
        "        \"keys\": sorted(kwargs),\n"
        "        \"has_assets\": \"assets\" in kwargs,\n"
        "        \"assets\": list(kwargs[\"assets\"]) if kwargs.get(\"assets\") is not None else None,\n"
        "    }\n"
        "    with open(LOG, \"a\", encoding=\"utf-8\") as handle:\n"
        "        handle.write(json.dumps(record, default=str) + \"\\n\")\n"
        "    return ProbeReport()\n"
    )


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
        "        for line in Path(asset_file).read_text(encoding=\"utf-8\").splitlines():\n"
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
        "    number = int(site[\"description\"].split(\":\")[0])\n"
        "    path = Path(asset_file)\n"
        "    lines = path.read_text(encoding=\"utf-8\").splitlines()\n"
        "    key, value = lines[number - 1].split(\"=\", 1)\n"
        "    lines[number - 1] = key + \"=\" + str(int(value) + 1)\n"
        "    path.write_text(\"\\n\".join(lines) + \"\\n\", encoding=\"utf-8\")\n"
    )


def build_fixture(repo_root):
    log_path = repo_root / "probe_calls.log"
    comp = repo_root / "specs" / "components" / "qux"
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
        "Reads a table asset.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n**R-QUX-001** - The table MUST map b to 2.\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\nNo callables.\n")
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the table\n"
        "When b is read\n"
        "Then it is 2\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Reads tables.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", "# Fake asset kind\n\nA kind for tests.\n")

    write(repo_root / "gen" / "qux" / "qux.py", "")
    write(repo_root / "gen" / "qux" / "data" / "table.txt", "a=1\nb=2\n")
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", kind_fake_source())
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler_source())
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source(log_path))

    write(
        repo_root / "verification" / "qux" / "generated-test" / "test_ac_qux_001.py",
        header_line() + "\n" + CACHED_TEST_BODY,
    )
    return log_path


def fallback_author(bundle):
    return {
        "component_id": "comp-qux",
        "criterion_id": CRITERION_ID,
        "model": "fake-model",
        "seed": 0,
        "prompt_version": "v1",
        "cache_hit": False,
        "file": {
            "path": "verification/qux/generated-test/test_ac_qux_001.py",
            "content": header_line() + "\n" + CACHED_TEST_BODY,
        },
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }


def find_criterion(report):
    for c in field(report, "criteria"):
        if field(c, "id") == CRITERION_ID:
            return c
    raise AssertionError("criterion " + CRITERION_ID + " missing from report")


def test_cached_asset_test_passes(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    report = verifier_orchestrator.verify("comp-qux", repo_root, test_author=fallback_author)

    criterion = find_criterion(report)
    assert field(criterion, "result") == "pass", repr(criterion)


def test_probe_calls_receive_declared_assets(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = build_fixture(repo_root)

    verifier_orchestrator.verify("comp-qux", repo_root, test_author=fallback_author)

    assert log_path.is_file(), "test-probe stand-in was never called"
    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls, "test-probe stand-in was never called"
    for call in calls:
        assert call["has_assets"], repr(call)
        assert call["assets"] == ["data/table.txt"], repr(call)