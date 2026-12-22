# hotdocs-criterion: sha256:0da04e71fcf78d47426db9fc258ca58555976b1d6cc6c4b05768ffa3ad4d8465
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
_MISSING = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def log_lines(path):
    path = Path(path)
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


def adapter_source(kind, base_result, guidance, log_path, ctrl_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = " + repr(kind) + "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_CTRL = " + repr(str(ctrl_path)) + "\n"
        "_BASE = " + repr(base_result) + "\n"
        "_GUIDANCE = " + repr(guidance) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return dict(_GUIDANCE)\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write('provision\\n')\n"
        "    result = json.loads(json.dumps(_BASE))\n"
        "    if os.path.exists(_CTRL):\n"
        "        with open(_CTRL) as f:\n"
        "            result.update(json.load(f))\n"
        "    return result\n"
    )


def component_md(assets_line, sealed):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if assets_line is not None:
        lines.append(assets_line)
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/foo/")
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    return "\n".join(lines)


class Ctx:
    pass


def make_repo(tmp_path, name, assets_line="assets: [fake:static/a.fake]", sealed=False):
    ctx = Ctx()
    base = tmp_path / name
    ctx.root = base / "repo"
    side = base / "side"
    side.mkdir(parents=True)
    ctx.root.mkdir(parents=True)
    ctx.py_log = side / "python.log"
    ctx.fake_log = side / "fake.log"
    ctx.py_ctrl = side / "python_ctrl.json"
    ctx.fake_ctrl = side / "fake_ctrl.json"
    ctx.dep_log = side / "deps.log"

    ctx.py_adapter = ctx.root / "gen" / "kind-python" / "kind_python.py"
    write(
        ctx.py_adapter,
        adapter_source(
            "python",
            {
                "ok": True,
                "reason": "",
                "versions": {"python": "3.12.4", "packages": PK},
                "lockfile_sha256": None,
                "interpreter": "/fake/python",
            },
            {"generator": "", "test_author": ""},
            ctx.py_log,
            ctx.py_ctrl,
        ),
    )

    ctx.fake_def = ctx.root / "specs" / "architecture" / "asset-kind-fake.md"
    write(ctx.fake_def, "# Asset kind fake\n\nA fixed definition text.\n")

    ctx.fake_adapter = ctx.root / "gen" / "kind-fake" / "kind_fake.py"
    write(
        ctx.fake_adapter,
        adapter_source(
            "fake",
            {
                "ok": True,
                "reason": "",
                "versions": {"fakec": "2.0.0"},
                "lockfile_sha256": None,
            },
            {"generator": "G.", "test_author": "T."},
            ctx.fake_log,
            ctx.fake_ctrl,
        ),
    )

    ctx.component_md = ctx.root / "specs" / "components" / "foo" / "component.md"
    write(ctx.component_md, component_md(assets_line, sealed))

    plant_stand_ins(ctx)
    return ctx


def plant_stand_ins(ctx):
    root = ctx.root
    log = repr(str(ctx.dep_log))
    write(
        root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "_LOG = " + log + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class SpecBundle:\n"
        "    def __init__(self, component_id):\n"
        "        self.component_id = component_id\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec = ''\n"
        "        self.interface = ''\n"
        "        self.constraints = ''\n"
        "        self.dependency_interfaces = {}\n"
        "        self.dependency_context = {}\n"
        "        self.dependency_usage = {}\n"
        "        self.vars = {}\n"
        "        self.glossary = ''\n"
        "        self.hint_code = None\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write('assemble ' + str(component_id) + ' ' + str(mode) + '\\n')\n"
        "    return SpecBundle(component_id)\n",
    )
    write(
        root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "GATE_VERSION = 'cc@1'\n",
    )
    write(root / "gen" / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
    write(
        root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = 'vo@1'\n",
    )
    write(
        root / "gen" / "license-scanner" / "license_scanner.py",
        "_LOG = " + log + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write('license scan\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'ls@1',\n"
        "        'evaluated': False,\n"
        "        'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None,\n"
        "        'block_threshold': None,\n"
        "        'blocked': False,\n"
        "        'matches': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n",
    )
    write(
        root / "gen" / "secret-scanner" / "secret_scanner.py",
        "_LOG = " + log + "\n"
        "\n"
        "\n"
        "class SecretScanResult:\n"
        "    def __init__(self):\n"
        "        self.scope = 'full'\n"
        "        self.gate_version = 'ss@1'\n"
        "        self.flagged = False\n"
        "        self.matches = []\n"
        "        self.allowed = []\n"
        "        self.digests = []\n"
        "        self.unused_allowlist_entries = []\n"
        "        self.notified = False\n"
        "        self.notification_delivery_error = None\n"
        "        self.cache_hit = False\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dict(self.__dict__)\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(_LOG, 'a') as f:\n"
        "        f.write('secret scan\\n')\n"
        "    return SecretScanResult()\n",
    )
    write(
        root / "gen" / "generator" / "generator.py",
        "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n",
    )


def expected_p(ctx):
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(ctx.py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }


def expected_e(ctx):
    return [
        expected_p(ctx),
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(ctx.fake_def),
            "adapter_sha256": sha(ctx.fake_adapter),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]


def write_manifest(ctx, spec_bundle_hash="H", assets=_MISSING):
    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
    }
    if assets is not _MISSING:
        manifest["assets"] = assets
    write(ctx.root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))


def check(ctx):
    return provenance_checker.check_provenance("comp-foo", "H", {}, ctx.root)


def test_current_key_assets_are_exactly_e(tmp_path):
    ctx = make_repo(tmp_path, "key")
    key = provenance_checker.current_provenance_key("comp-foo", ctx.root)
    assert field(key, "assets") == expected_e(ctx)


def test_manifest_with_e_is_a_hit(tmp_path):
    ctx = make_repo(tmp_path, "hit")
    write_manifest(ctx, assets=expected_e(ctx))
    result = check(ctx)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_changed_definition_misses_with_assets_differ(tmp_path):
    ctx = make_repo(tmp_path, "defchange")
    write_manifest(ctx, assets=expected_e(ctx))
    ctx.fake_def.write_text("# Asset kind fake\n\nA different definition text.\n")
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_failure_is_environment_unavailable(tmp_path):
    ctx = make_repo(tmp_path, "fakefail")
    write_manifest(ctx, assets=expected_e(ctx))
    ctx.fake_ctrl.write_text(json.dumps({"ok": False, "reason": "fake needs fakec >= 2"}))
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == "fake needs fakec >= 2"


def test_unknown_kind_is_environment_error(tmp_path):
    ctx = make_repo(tmp_path, "nokind", assets_line="assets: [nokind:static/b.x]")
    write_manifest(ctx, assets=expected_e(ctx))
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == "unknown asset kind: nokind"


def test_python_provision_failure_stops_before_fake(tmp_path):
    ctx = make_repo(tmp_path, "pyfail")
    write_manifest(ctx, assets=expected_e(ctx))
    reason = "python environment: requirements.lock does not pin pytest"
    ctx.py_ctrl.write_text(json.dumps({"ok": False, "reason": reason}))
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == reason
    assert log_lines(ctx.fake_log) == []


def test_component_md_removed_assets_are_python_only(tmp_path):
    ctx = make_repo(tmp_path, "nocomp")
    ctx.component_md.unlink()
    key = provenance_checker.current_provenance_key("comp-foo", ctx.root)
    p = expected_p(ctx)
    assert field(key, "assets") == [p]
    write_manifest(ctx, assets=[p])
    result = check(ctx)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_has_no_assets_and_calls_no_adapter(tmp_path):
    ctx = make_repo(tmp_path, "sealed", sealed=True)
    key = provenance_checker.current_provenance_key("comp-foo", ctx.root)
    assert field(key, "assets") == []
    assert log_lines(ctx.py_log) == []
    assert log_lines(ctx.fake_log) == []


def test_manifest_without_assets_field_misses(tmp_path):
    ctx = make_repo(tmp_path, "noassets")
    write_manifest(ctx)
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_with_null_assets_misses(tmp_path):
    ctx = make_repo(tmp_path, "nullassets")
    write_manifest(ctx, assets=None)
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_without_assets_field_misses_with_component_md_removed(tmp_path):
    ctx = make_repo(tmp_path, "noassets_nocomp")
    ctx.component_md.unlink()
    write_manifest(ctx)
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_manifest_with_null_assets_misses_with_component_md_removed(tmp_path):
    ctx = make_repo(tmp_path, "nullassets_nocomp")
    ctx.component_md.unlink()
    write_manifest(ctx, assets=None)
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_other_hash_misses_without_calling_adapters(tmp_path):
    ctx = make_repo(tmp_path, "otherhash")
    write_manifest(ctx, spec_bundle_hash="OTHER", assets=expected_e(ctx))
    result = check(ctx)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert log_lines(ctx.py_log) == []
    assert log_lines(ctx.fake_log) == []