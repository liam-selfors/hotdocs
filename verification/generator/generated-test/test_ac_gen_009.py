# hotdocs-criterion: sha256:3a9f32261da02ae06dd02a663b26679daecaa7019a59951967b0891dfbe10611
import json
from pathlib import Path

import pytest

import generator


PYTHON_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"python\"\n"
    "\n"
    "\n"
    "def layout_errors(code_dir):\n"
    "    return [\"bad.py:1: SyntaxError: x\"] if (Path(code_dir) / \"bad.py\").exists() else []\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.12\"}, \"lockfile_sha256\": None, \"interpreter\": \"/fake/python\"}\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_python_adapter(repo_root):
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PYTHON_ADAPTER, encoding="utf-8")


def write_component(repo_root, slug, sealed):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Widget Maker",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/" + slug + "/")
    else:
        lines.append("sealed: false")
    lines.append("---")
    lines.append("")
    lines.append("# Widget Maker")
    lines.append("")
    path = repo_root / "specs" / "components" / slug / "component.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def make_bundle(component_id):
    return {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "make_widget() -> str",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def make_mock(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "text": "",
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


@pytest.mark.parametrize("exemption", ["sealed-component", "pinned-override"])
def test_refused_before_any_model_call(tmp_path, monkeypatch, exemption):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_python_adapter(repo_root)

    if exemption == "sealed-component":
        slug = "widget-maker"
        write_component(repo_root, slug, sealed=True)
    else:
        slug = "gadget-maker"
        write_component(repo_root, slug, sealed=False)
        overrides = repo_root / "gen" / slug / ".overrides.json"
        overrides.parent.mkdir(parents=True, exist_ok=True)
        overrides.write_text(json.dumps(["gadget_maker.py"]), encoding="utf-8")
        (repo_root / "gen" / slug / "gadget_maker.py").write_text(
            "PINNED = True\n", encoding="utf-8"
        )

    log_path = tmp_path / "model_calls.log"
    backend = make_mock(log_path)

    result = generator.generate(
        make_bundle("comp-" + slug),
        "mock:model",
        repo_root=repo_root,
        llm_backend=backend,
    )

    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""
    assert field(result, "files") == {}
    assert field(result, "model_call_error") is None
    refused = field(result, "refused")
    assert isinstance(refused, str)
    assert refused == exemption
    assert field(result, "cache_hit") is False

    if exemption == "pinned-override":
        assert (repo_root / "gen" / slug / "gadget_maker.py").read_text(
            encoding="utf-8"
        ) == "PINNED = True\n"