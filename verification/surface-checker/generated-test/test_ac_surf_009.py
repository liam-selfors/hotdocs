# hotdocs-criterion: sha256:17f47192ba9dd8ffa6a1a1bedc0321a71ea758efd93a63bd34936cade59f7979
import sys
from pathlib import Path

import surface_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PYTHON_ADAPTER = (
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

PAGE_VIEWS_SOURCE = (
    "def count_views():\n"
    "    return 0\n"
)

DAILY_JOB_BASE = (
    "import importlib.util\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _load(slug):\n"
    "    path = Path(__file__).resolve().parent.parent / slug / (slug.replace('-', '_') + '.py')\n"
    "    spec = importlib.util.spec_from_file_location(slug.replace('-', '_'), path)\n"
    "    module = importlib.util.module_from_spec(spec)\n"
    "    spec.loader.exec_module(module)\n"
    "    return module\n"
    "\n"
    "\n"
    "pv = _load('page-views')\n"
    "\n"
    "\n"
    "def collect(tables):\n"
    "    page_views = tables['page_views']\n"
    "    return page_views.c.view_date, page_views.join, pv.count_views\n"
)

DAILY_JOB_EXTRA = (
    "\n"
    "\n"
    "def report(page_views):\n"
    "    return page_views.missing_a\n"
    "\n"
    "\n"
    "def total():\n"
    "    return page_views.missing_b\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root, daily_job_source):
    repo_root.mkdir(parents=True, exist_ok=True)
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)

    comp_dir = repo_root / "specs" / "components" / "daily-job"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-daily-job\n"
        "title: Daily job\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [comp-page-views]\n"
        "---\n"
        "\n"
        "# Daily job\n",
    )
    _write(comp_dir / "interface" / "library.md", "# Library\n")

    # No specs/components/page-views/ directory, by design.
    _write(repo_root / "gen" / "page-views" / "page_views.py", PAGE_VIEWS_SOURCE)
    _write(repo_root / "gen" / "daily-job" / "daily_job.py", daily_job_source)
    assert not (repo_root / "specs" / "components" / "page-views").exists()
    return repo_root


def _line_of(source, needle):
    lines = [i + 1 for i, line in enumerate(source.splitlines()) if needle in line]
    assert len(lines) >= 1
    return min(lines)


def test_bound_name_in_scope_is_not_the_dependency_ok(tmp_path):
    repo_root = _build_repo(tmp_path / "repo_ok", DAILY_JOB_BASE)

    report = surface_checker.check_surface("comp-daily-job", repo_root)

    findings = field(report, "findings")
    assert field(report, "ok") is True, findings
    assert list(findings) == []


def test_unbound_function_follows_file_scope_module_name(tmp_path):
    source = DAILY_JOB_BASE + DAILY_JOB_EXTRA
    repo_root = _build_repo(tmp_path / "repo_bad", source)

    report = surface_checker.check_surface("comp-daily-job", repo_root)

    n = _line_of(source, "page_views.missing_b")
    expected_message = (
        "page-views has no missing_b, which the candidate uses at daily_job.py:"
        + str(n)
    )

    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "dependency_name", findings
    assert field(finding, "message") == expected_message, findings
    assert field(report, "ok") is False