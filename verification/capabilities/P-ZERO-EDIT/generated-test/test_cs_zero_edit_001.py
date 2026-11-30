# hotdocs-criterion: sha256:850026c1c1288100dd8775427a9261eb3f8911761c96bf61e5a78f498d128503
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves
gen/<component>/ holding only what generation wrote plus the provenance
manifest, with every gate passing and no hand edit in between.

The real `component_gate_runner`, `generation-loop`, `generator`,
`llm-endpoint`, `cache-manager`, `provenance-tracker` and
`provenance-writer` run (loaded from the tool root). Only the gates whose
work is not under test here (provenance lookup, bundle assembly, surface
check, verification, scanners and the python asset adapter) are faked,
under a fresh repo_root, in flat-module shape.
"""

import json
import re
import sys
import textwrap
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODEL = "anthropic:claude-opus-5-5"
BUNDLE_HASH = "sha256:" + "ab" * 32
WIDGET_SOURCE = "def double(n):\n    return n * 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_spec_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n\n"
        "# Widget\n\n"
        "## Purpose\n\n"
        "Doubles numbers.\n",
    )
    write(comp / "requirements" / "R-WIDGET-001.md",
          "# R-WIDGET-001\n\n`double(n)` MUST return `n * 2`.\n")
    write(comp / "acceptance" / "AC-WIDGET-001.md",
          "# AC-WIDGET-001\n\nCovers: R-WIDGET-001\nKind: generated-test\n\n"
          "```gherkin\nGiven n is 21\nWhen double(n) is called\nThen the result is 42\n```\n")
    write(comp / "interface" / "library.md",
          "# Library\n\n```\ndouble(n: int) -> int\n```\n\n"
          "One module file, `widget.py`.\n")
    write(comp / "constraints.md", "# Constraints\n\nPure Python, no dependencies.\n")


def fake_provenance_checker():
    return textwrap.dedent('''
        class _Key:
            def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):
                self.spec_bundle_hash = spec_bundle_hash
                self.spec_bundle_parts = spec_bundle_parts
                self.gate_versions = gate_versions
                self.assets = assets
                self.drivers = drivers


        def current_sealed_key(component_id, repo_root):
            return None


        def current_provenance_key(component_id, repo_root):
            return _Key(
                BUNDLE_HASH,
                {"spec": BUNDLE_HASH, "dependency_code": BUNDLE_HASH},
                {
                    "compiler": "criterion-compiler@1.0.0",
                    "generated_test": "generated_test@3.0.0",
                    "verifier": "verifier-orchestrator@4.0.0",
                    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
                    "secret_scanner": "secret_scanner@0.0.0",
                    "generator": "generator@3.2.0+v12",
                },
                [{"kind": "python", "path": ".", "definition_sha256": None,
                  "adapter_sha256": "sha256:" + "0" * 64,
                  "versions": {"python": "3.14.6"}, "lockfile_sha256": None}],
                [],
            )


        def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
            return {"hit": False, "reason": "no manifest", "verification_report": None,
                    "license_scan": None, "secret_scan": None}


        def check_sealed_provenance(component_id, repo_root):
            return {"hit": False, "sealed": False, "reason": "not_sealed",
                    "verification_report": None, "license_scan": None, "secret_scan": None,
                    "owners": None, "source_hash": None, "written_at": None}
    ''').replace("BUNDLE_HASH", repr(BUNDLE_HASH))


def fake_spec_bundle_assembler(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        + textwrap.dedent('''
        class SpecBundle:
            _FIELDS = ("component_id", "spec_bundle_hash", "spec", "interface", "constraints",
                       "dependency_interfaces", "dependency_context", "dependency_usage",
                       "vars", "glossary", "hint_code", "spec_bundle_parts")

            def __init__(self, **kwargs):
                for name in self._FIELDS:
                    setattr(self, name, kwargs[name])

            def __getitem__(self, key):
                if key not in self._FIELDS:
                    raise KeyError(key)
                return getattr(self, key)

            def get(self, key, default=None):
                return getattr(self, key) if key in self._FIELDS else default

            def keys(self):
                return list(self._FIELDS)


        class CriterionBundle:
            _FIELDS = ("component_id", "criterion_id", "covers", "criterion_text",
                       "requirement_text", "interface", "glossary",
                       "dependency_interfaces", "testing")

            def __init__(self, **kwargs):
                for name in self._FIELDS:
                    setattr(self, name, kwargs[name])

            def __getitem__(self, key):
                if key not in self._FIELDS:
                    raise KeyError(key)
                return getattr(self, key)

            def get(self, key, default=None):
                return getattr(self, key) if key in self._FIELDS else default


        INTERFACE = "# Library\\n\\n```\\ndouble(n: int) -> int\\n```\\n\\nOne module file, `widget.py`."


        def assemble(component_id, repo_root, mode="cold"):
            with open(LOG, "a") as f:
                f.write(json.dumps({"component_id": component_id, "mode": mode}) + "\\n")
            return SpecBundle(
                component_id=component_id,
                spec_bundle_hash=BUNDLE_HASH,
                spec="# Widget\\n\\nR-WIDGET-001: `double(n)` MUST return `n * 2`.",
                interface=INTERFACE,
                constraints="Pure Python, no dependencies.",
                dependency_interfaces={},
                dependency_context={},
                dependency_usage={},
                vars={},
                glossary="",
                hint_code=None if mode == "cold" else {},
                spec_bundle_parts={"spec": BUNDLE_HASH, "dependency_code": BUNDLE_HASH},
            )


        def assemble_criterion(component_id, criterion_id, repo_root):
            return CriterionBundle(
                component_id=component_id, criterion_id=criterion_id,
                covers="R-WIDGET-001",
                criterion_text="Given n is 21 When double(n) is called Then the result is 42",
                requirement_text="`double(n)` MUST return `n * 2`.",
                interface=INTERFACE, glossary="", dependency_interfaces={}, testing="",
            )
        ''')
    )


def fake_surface_checker():
    return textwrap.dedent('''
        GATE_VERSION = "surface-checker@1.2.0"


        def check_surface(component_id, repo_root, code_dir=None):
            return {"ok": True, "findings": []}
    ''')


def fake_verifier(log_path):
    return (
        "import importlib.util\nimport json\nimport sys\nimport uuid\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        + textwrap.dedent('''
        GATE_VERSION = "verifier-orchestrator@4.0.0"
        DEFAULT_TEST_TIMEOUT = 300.0


        def verify(component_id, repo_root, judge=None, test_author=None):
            slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
            path = Path(repo_root) / "gen" / slug / "widget.py"
            ok = False
            if path.is_file():
                name = "widget_under_verify_" + uuid.uuid4().hex
                old = sys.dont_write_bytecode
                sys.dont_write_bytecode = True
                try:
                    spec = importlib.util.spec_from_file_location(name, path)
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[name] = module
                    spec.loader.exec_module(module)
                    ok = module.double(21) == 42
                except Exception:
                    ok = False
                finally:
                    sys.dont_write_bytecode = old
                    sys.modules.pop(name, None)
            with open(LOG, "a") as f:
                f.write(json.dumps({"component_id": component_id, "ok": ok}) + "\\n")
            result = "pass" if ok else "fail"
            criterion = {"id": "AC-WIDGET-001", "covers": "R-WIDGET-001",
                         "kind": "generated-test", "result": result}
            if not ok:
                criterion["failure_detail"] = {"message": "double(21) != 42",
                                               "expected": 42, "actual": None}
                criterion["failure_origin"] = "implementation"
            return {
                "component_id": component_id,
                "criteria": [criterion],
                "requirement_results": {"R-WIDGET-001": result},
                "interface_drift": False,
                "mutation_score": 1.0 if ok else None,
                "mutation_error": None,
                "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                            "adapter_sha256": "sha256:" + "0" * 64,
                            "versions": {"python": "3.14.6"}, "lockfile_sha256": None}],
                "drivers": [],
                "overall": result,
            }
        ''')
    )


def fake_license_scanner():
    return textwrap.dedent('''
        def gate_version(repo_root):
            return "license_scanner@4.0.3+9f2c41ab07de"


        def scan(component_id, repo_root):
            return {"component_id": component_id,
                    "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
                    "similarity_score": 0.0, "blocked": False, "matches": []}
    ''')


def fake_secret_scanner():
    return textwrap.dedent('''
        def gate_version(repo_root):
            return "secret_scanner@0.0.0"


        def scan(repo_root):
            return {"scope": "repo", "gate_version": "secret_scanner@0.0.0",
                    "flagged": False, "matches": []}
    ''')


def fake_kind_python():
    return textwrap.dedent('''
        import sys
        from pathlib import Path

        KIND = "python"
        GATE_VERSION = "kind-python@1.0.0"


        class AssetError(Exception):
            pass


        def layout_errors(asset_file):
            return []


        def surface(asset_file):
            return {"names": []}


        def provision(repo_root):
            return {"ok": True, "reason": "",
                    "versions": {"python": "3.14.6", "packages": "sha256:" + "0" * 64},
                    "lockfile_sha256": None, "interpreter": sys.executable}


        def asset_runner(asset_file):
            def run(name, args):
                raise AssetError("not used")
            return run


        def strength_sites(asset_file):
            return []


        def apply_site(asset_file, site):
            return None


        def guidance():
            return {"generator": "", "test_author": ""}
    ''')


def install_fakes(repo_root, logs):
    gen = repo_root / "gen"
    write(gen / "provenance-checker" / "provenance_checker.py", fake_provenance_checker())
    write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
          fake_spec_bundle_assembler(logs / "assemble.log"))
    write(gen / "surface-checker" / "surface_checker.py", fake_surface_checker())
    write(gen / "verifier-orchestrator" / "verifier_orchestrator.py",
          fake_verifier(logs / "verify.log"))
    write(gen / "license-scanner" / "license_scanner.py", fake_license_scanner())
    write(gen / "secret-scanner" / "secret_scanner.py", fake_secret_scanner())
    write(gen / "kind-python" / "kind_python.py", fake_kind_python())


def make_backend(log_path):
    nonce_re = re.compile(r"-----BEGIN FILE ([0-9a-f]{32}): ")

    def backend(prompt, model, **params):
        match = nonce_re.search(prompt)
        with open(log_path, "a") as f:
            f.write(json.dumps({"model": model, "nonce_found": bool(match)}) + "\n")
        if match is None:
            return {"text": "no nonce", "model": model, "backend": "mock",
                    "model_call_error": None}
        nonce = match.group(1)
        text = (
            "Here is the component.\n"
            + "-----BEGIN FILE " + nonce + ": widget.py-----\n"
            + WIDGET_SOURCE
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def files_under(directory):
    found = set()
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def read_lines(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    build_spec_corpus(repo_root)
    install_fakes(repo_root, logs)

    gen_dir = repo_root / "gen" / SLUG
    # The spec merge has happened; nobody has touched gen/widget/.
    assert not gen_dir.exists()

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, make_backend(logs / "model.log"),
    )

    # Every gate passes.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False, field(result, "block_reason")
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # The pipeline itself did the work: a model call, a verification of the
    # generated code, a cold bundle.
    model_calls = read_lines(logs / "model.log")
    assert model_calls and all(c["nonce_found"] for c in model_calls)
    verify_calls = read_lines(logs / "verify.log")
    assert verify_calls and verify_calls[-1]["ok"] is True
    assert any(c["mode"] == "cold" for c in read_lines(logs / "assemble.log"))

    # gen/widget/ holds only what generation wrote plus the provenance
    # manifest, byte-for-byte as the model produced it: no human edit.
    assert gen_dir.is_dir()
    assert files_under(gen_dir) == {"widget.py", ".provenance.json"}
    assert (gen_dir / "widget.py").read_text(encoding="utf-8") == WIDGET_SOURCE
    assert not (gen_dir / ".overrides.json").exists()

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == BUNDLE_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"
    assert manifest["license_scan"]["blocked"] is not True
    assert manifest["secret_scan"]["flagged"] is not True