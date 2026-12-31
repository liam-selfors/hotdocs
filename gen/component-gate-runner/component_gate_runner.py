"""Component gate runner: one component through its gauntlet (hotdocs generate)."""

import dataclasses
import enum
import importlib.util
import json
import math
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePath

USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text] | hotdocs generate --reverify-only "
    "(<component-id>... | --all-stale) [--model=<model-id>] [--seed=<n>] "
    "[--reauthor=<AC-id>,...] [--allow-gaps] [--repo-root=<dir>] [--format=json|text]"
)

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
    "tests differ",
    "records differ",
)
_REVERIFY_ONLY_REASONS = tuple(r for r in _REVERIFY_REASONS if r != "spec_bundle_hash differs")
_NO_AUTHOR = "test authoring failed: none: no test author"
_OUTCOME_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return obj is not None and hasattr(obj, name)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _test_name(criterion_id):
    return "test_" + criterion_id.lower().replace("-", "_") + ".py"


def _first_line(path):
    return path.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0].rstrip("\r")


def _criteria_of_kind(root, slug, kind):
    want = "Kind: " + kind
    out = []
    for p in sorted((root / "specs" / "components" / slug / "acceptance").glob("*.md")):
        if any(line.strip() == want for line in p.read_text(encoding="utf-8").splitlines()):
            out.append(p.stem)
    return out


def _frontmatter(path):
    import yaml

    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for j in range(1, len(lines)):
        if lines[j].strip() == "---":
            data = yaml.safe_load("\n".join(lines[1:j]))
            return data if isinstance(data, dict) else {}
    return {}


def _read_manifest(root, slug):
    path = root / "gen" / slug / ".provenance.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _failing(report):
    return [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]


def _all_env(report):
    failing = _failing(report)
    return bool(failing) and all(_get(c, "failure_origin") == "environment" for c in failing)


def _passes(report, license_scan):
    return _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True


def _first_message(failing):
    message = _get(_get(failing[0], "failure_detail"), "message")
    return message if message else "unknown"


def _model_line(component_id, ids):
    return (
        f"{component_id} needs a model to re-verify {', '.join(sorted(ids))}: "
        "pass --model=<provider>:<model>"
    )


def _result(component_id, **fields):
    result = {
        "component_id": component_id,
        "provenance_hit": False,
        "reverified": False,
        "blocked": False,
        "block_reason": None,
        "model_call_error": None,
        "surface_report": None,
        "verification": None,
        "attempts": [],
        "contradictions": [],
        "license_scan": None,
        "secret_scan": None,
        "removed_tests": [],
        "miss_reason": None,
        "notes": [],
    }
    result.update(fields)
    return result


def _tool_root():
    here = Path(__file__).resolve().parent
    for d in [here, *here.parents]:
        if d.name == "gen":
            return d.parent
    return here.parent


class _Deps:
    """Loads each dependency afresh per run, on its first call."""

    def __init__(self, repo_root):
        self.repo_root = repo_root
        self.mods = {}

    def __call__(self, slug):
        if slug not in self.mods:
            module = slug.replace("-", "_")
            directory = Path(self.repo_root) / "gen" / slug
            if not directory.is_dir():
                directory = _tool_root() / "gen" / slug
            spec = importlib.util.spec_from_file_location(module, directory / f"{module}.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[module] = mod
            spec.loader.exec_module(mod)
            self.mods[slug] = mod
        return self.mods[slug]


# ---------------------------------------------------------------- to_json


def to_json(value):
    try:
        return _to_json(value)
    except Exception:
        try:
            return repr(value)
        except Exception:
            return "<unrepresentable>"


def _to_json(v):
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else repr(v)
    if isinstance(v, Mapping):
        return {(k if isinstance(k, str) else str(k)): to_json(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [to_json(x) for x in v]
    if isinstance(v, (set, frozenset)):
        items = [to_json(x) for x in v]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).decode("utf-8", errors="replace")
    if isinstance(v, PurePath):
        return str(v)
    if isinstance(v, enum.Enum):
        return to_json(v.value)
    to_dict = getattr(v, "to_dict", None)
    if callable(to_dict):
        return to_json(to_dict())
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: to_json(getattr(v, f.name, None)) for f in dataclasses.fields(v)}
    if hasattr(v, "__dict__"):
        return {
            k: to_json(x)
            for k, x in vars(v).items()
            if not k.startswith("_") and not callable(x)
        }
    return repr(v)


# ---------------------------------------------------------------- sealed


def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key, reverify_only):
    if reverify_only:
        check = deps("provenance-checker").check_sealed_provenance(component_id, repo_root)
        if _get(check, "hit"):
            return _result(
                component_id,
                provenance_hit=True,
                verification=_get(check, "verification_report"),
                license_scan=_get(check, "license_scan"),
                secret_scan=_get(check, "secret_scan"),
            )
    if reverify_only and model is None:
        need = _criteria_of_kind(Path(repo_root), _slug(component_id), "llm-judge")
        if need:
            return _result(
                component_id,
                blocked=True,
                block_reason="model_needed",
                notes=[_model_line(component_id, need)],
            )
        report = deps("verifier-orchestrator").verify(component_id, repo_root)
    else:
        test_author, judge = deps("generation-loop").make_closures(model, seed, repo_root, llm_backend)
        report = deps("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author
        )
    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)
    inputs = {
        "component_id": component_id,
        "owners": _get(sealed_key, "owners"),
        "source_path": _get(sealed_key, "source_path"),
        "source_hash": _get(sealed_key, "source_hash"),
        "verifier_version": _get(sealed_key, "verifier_version"),
        "verification_report": report,
    }
    deps("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
    failed = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=failed,
        block_reason="verification_failed" if failed else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


# ---------------------------------------------------------------- non-sealed


class _Run:
    def __init__(self, deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
                 max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps, reverify_only):
        self.deps = deps
        self.cid = component_id
        self.repo_root = repo_root
        self.model = model
        self.seed = seed
        self.llm_backend = llm_backend
        self.retry_feedback = retry_feedback
        self.max_attempts = max_attempts
        self.mode = mode
        self.allow_unisolated_exec = allow_unisolated_exec
        self.reauthor = reauthor
        self.allow_gaps = allow_gaps
        self.reverify_only = reverify_only
        self.slug = _slug(component_id)
        self.root = Path(repo_root)
        self.tmp = None
        self.removed = []
        self.contradictions = []
        self.notes = []
        self.miss_reason = None
        self.key = None

    def result(self, **fields):
        base = {
            "removed_tests": sorted(self.removed),
            "contradictions": self.contradictions,
            "miss_reason": self.miss_reason,
            "notes": list(self.notes),
        }
        base.update(fields)
        return _result(self.cid, **base)

    # -- R-GATE-013

    def _snapshot(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="hotdocs-gate-"))
        for name in ("gen", "verification"):
            src = self.root / name / self.slug
            if src.is_dir():
                shutil.copytree(src, self.tmp / name, symlinks=True)

    def _keep_failed(self):
        failed = self.root / ".hotdocs" / "failed" / self.cid
        if failed.exists():
            shutil.rmtree(failed)
        failed.mkdir(parents=True)
        for name in ("gen", "verification"):
            src = self.root / name / self.slug
            if src.is_dir():
                shutil.copytree(src, failed / name, symlinks=True)
        for name in ("gen", "verification"):
            dst = self.root / name / self.slug
            if dst.exists():
                shutil.rmtree(dst)
            saved = self.tmp / name
            if saved.is_dir():
                shutil.copytree(saved, dst, symlinks=True)

    # -- deletions

    def _gt_dir(self):
        return self.root / "verification" / self.slug / "generated-test"

    def _remove_unasked(self):
        gt = self._gt_dir()
        if not gt.is_dir():
            return
        wanted = {_test_name(i) for i in _criteria_of_kind(self.root, self.slug, "generated-test")}
        for p in sorted(gt.iterdir()):
            name = p.name
            if p.is_file() and name.startswith("test_") and name.endswith(".py") and name not in wanted:
                p.unlink()
                self.removed.append(f"verification/{self.slug}/generated-test/{name}")

    def _remove_changed(self, code_changes):
        prefix = f"verification/{self.slug}/generated-test/"
        for rel in code_changes:
            rel = str(rel)
            if rel.startswith(prefix):
                p = self.root / rel
                if p.exists():
                    p.unlink()
                    self.removed.append(rel)

    def _delete_reauthor(self):
        for criterion_id in self.reauthor or []:
            p = self._gt_dir() / _test_name(criterion_id)
            if p.exists():
                p.unlink()

    def _stale(self, headers):
        stale = []
        for criterion_id, header in headers.items():
            p = self._gt_dir() / _test_name(criterion_id)
            if not p.is_file() or _first_line(p) != header:
                stale.append(criterion_id)
        return sorted(stale)

    # -- entry

    def execute(self):
        pc = self.deps("provenance-checker")
        self.key = pc.current_provenance_key(self.cid, self.repo_root)
        key = self.key
        check = pc.check_provenance(
            self.cid,
            _get(key, "spec_bundle_hash"),
            _get(key, "gate_versions"),
            self.repo_root,
            _get(key, "spec_bundle_parts"),
        )
        try:
            if self.reverify_only:
                self._snapshot()
            hit = bool(_get(check, "hit"))
            code_changes = _get(check, "code_changes") or []
            self._remove_unasked()
            gen_changed = False
            if not hit:
                self._remove_changed(code_changes)
                gen_changed = any(str(p).startswith(f"gen/{self.slug}/") for p in code_changes)
            if not self.reverify_only:
                self._snapshot()
            result = self._decide(check, hit, gen_changed)
            if result["blocked"]:
                self._keep_failed()
            return result
        finally:
            if self.tmp is not None:
                shutil.rmtree(self.tmp, ignore_errors=True)

    def _decide(self, check, hit, gen_changed):
        reason = _get(check, "reason")
        vr = _get(check, "verification_report")
        ls = _get(check, "license_scan")
        ss = _get(check, "secret_scan")
        short = hit and _get(vr, "overall") == "pass" and _get(ls, "blocked") is not True
        reauthoring = bool(self.reauthor)
        check_notes = list(_get(check, "notes") or [])
        if short and not reauthoring:
            return self._hit(vr, ls, ss, check_notes)

        self.miss_reason = reason
        self.notes = check_notes
        self._delete_reauthor()
        try:
            contradictions = self.deps("spec-reviewer").open_contradictions(self.cid, self.repo_root)
        except Exception:
            contradictions = []
        self.contradictions = contradictions if contradictions is not None else []
        if contradictions and not self.allow_gaps:
            return self.result(blocked=True, block_reason="spec_contradiction")

        reasons = _REVERIFY_ONLY_REASONS if self.reverify_only else _REVERIFY_REASONS
        if (short and reauthoring) or (reason in reasons and not gen_changed):
            out = self._reverify()
            if out[0] == "model_needed":
                self.notes.append(_model_line(self.cid, out[1]))
                return self.result(blocked=True, block_reason="model_needed")
            _, report, license_scan, secret_scan = out
            if _passes(report, license_scan):
                self._write_from_manifest(report, license_scan, secret_scan, _read_manifest(self.root, self.slug))
                return self.result(
                    reverified=True, verification=report,
                    license_scan=license_scan, secret_scan=secret_scan,
                )
            if self.reverify_only:
                return self.result(
                    blocked=True, block_reason="reverify_failed", verification=report,
                    license_scan=license_scan, secret_scan=secret_scan,
                )
        elif self.reverify_only:
            return self.result(blocked=True, block_reason="reverify_refused")
        return self._generate()

    # -- 1a

    def _reverify(self):
        vo = self.deps("verifier-orchestrator")
        if self.reverify_only and self.model is None:
            headers = self.deps("spec-bundle-assembler").criterion_headers(self.cid, self.repo_root)
            need = set(_criteria_of_kind(self.root, self.slug, "llm-judge")) | set(self._stale(headers))
            if need:
                return ("model_needed", sorted(need))
            report = vo.verify(self.cid, self.repo_root)
            failing = _failing(report)
            if (
                _get(report, "overall") != "pass"
                and failing
                and all(_get(_get(c, "failure_detail"), "message") == _NO_AUTHOR for c in failing)
            ):
                return ("model_needed", sorted(_get(c, "id") for c in failing))
        else:
            test_author, judge = self.deps("generation-loop").make_closures(
                self.model, self.seed, self.repo_root, self.llm_backend
            )
            report = vo.verify(self.cid, self.repo_root, judge=judge, test_author=test_author)
        license_scan = self.deps("license-scanner").scan(self.cid, self.repo_root)
        secret_scan = self.deps("secret-scanner").scan(self.repo_root)
        return ("ran", report, license_scan, secret_scan)

    def _inputs(self, generation_result, report, license_scan, secret_scan, attempts, history):
        key = self.key
        return {
            "component_id": self.cid,
            "generation_result": generation_result,
            "verification_report": report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": attempts,
            "attempt_history": history,
            "gate_versions": _get(key, "gate_versions"),
            "spec_bundle_parts": _get(key, "spec_bundle_parts"),
            "indirect_code": _get(key, "indirect_code"),
            "testing_hash": _get(key, "testing_hash"),
        }

    def _write_from_manifest(self, report, license_scan, secret_scan, manifest):
        generation_result = {
            "files": {},
            "spec_bundle_hash": _get(self.key, "spec_bundle_hash"),
            "model": manifest.get("model_pin"),
            "prompt_version": manifest.get("prompt_version"),
            "retry_feedback": manifest.get("retry_feedback"),
        }
        for k, v in (manifest.get("generation") or {}).items():
            if k != "generator_version":
                generation_result[k] = v
        inputs = self._inputs(
            generation_result, report, license_scan, secret_scan,
            manifest.get("attempts"), manifest.get("attempt_history"),
        )
        self.deps("provenance-writer").write_provenance(self.cid, inputs, self.repo_root)

    # -- 1b

    def _refresh(self, manifest, miss_reason):
        report = manifest.get("verification_report")
        license_scan = manifest.get("license_scan")
        secret_scan = manifest.get("secret_scan")
        self._write_from_manifest(report, license_scan, secret_scan, manifest)
        self.miss_reason = miss_reason
        return self.result(
            reverified=True, verification=report,
            license_scan=license_scan, secret_scan=secret_scan,
        )

    def _hit(self, vr, ls, ss, check_notes):
        manifest = _read_manifest(self.root, self.slug)
        m_ic = manifest.get("indirect_code")
        m_th = manifest.get("testing_hash")
        k_ic = _get(self.key, "indirect_code")
        k_th = _get(self.key, "testing_hash")
        testing_exists = (self.root / "specs" / "components" / self.slug / "testing.md").exists()
        ic_differs = bool(k_ic) if m_ic is None else m_ic != k_ic
        th_differs = (isinstance(m_th, str) and m_th != k_th) or (m_th is None and testing_exists)

        if th_differs:
            headers = self.deps("spec-bundle-assembler").criterion_headers(self.cid, self.repo_root)
            stale = self._stale(headers)
            if stale:
                return self._stale_path(stale, check_notes)
            if not ic_differs:
                return self._refresh(manifest, "testing hash differs")
        if ic_differs:
            return self._indirect(manifest, m_ic, k_ic, check_notes)
        return self.result(provenance_hit=True, verification=vr, license_scan=ls, secret_scan=ss)

    def _stale_path(self, stale, check_notes):
        ids = ", ".join(stale)
        self.miss_reason = f"tests stale: {ids}"
        if self.reverify_only:
            return self.result(blocked=True, block_reason="reverify_refused")
        print(
            f"{self.cid}: tests stale ({ids}): testing.md or a file on its Uses: line "
            "changed since the record; authoring them again",
            file=sys.stderr,
        )
        _, report, license_scan, secret_scan = self._reverify()
        if _passes(report, license_scan):
            self._write_from_manifest(report, license_scan, secret_scan, _read_manifest(self.root, self.slug))
            return self.result(
                reverified=True, verification=report,
                license_scan=license_scan, secret_scan=secret_scan,
            )
        failing = _failing(report)
        if _all_env(report):
            self.miss_reason = f"tests stale: {ids}: tests fail in this environment ({_first_message(failing)})"
            return self.result(
                blocked=True, block_reason="environment_failed", verification=report,
                license_scan=license_scan, secret_scan=secret_scan,
            )
        failed_ids = [_get(c, "id") for c in failing]
        fresh = sorted(i for i in failed_ids if i in stale)
        others = sorted(i for i in failed_ids if i not in stale)
        line = f"{self.cid}: freshly authored tests fail against the committed code: {', '.join(fresh)}"
        if others:
            line += f"; committed tests failing too: {', '.join(others)}"
        line += "; regenerating"
        print(line, file=sys.stderr)
        self.notes = check_notes + [line]
        return self._generate()

    def _depends_on(self, slug):
        fm = _frontmatter(self.root / "specs" / "components" / slug / "component.md")
        return list(fm.get("depends_on") or [])

    def _indirect_dep(self, m_ic, k_ic):
        k = k_ic or {}

        def differs(s):
            return s in k and (s not in m_ic or m_ic[s] != k[s])

        visited = {self.slug}

        def walk(slug, trail):
            for dep_id in self._depends_on(slug):
                s = _slug(str(dep_id))
                if s in visited:
                    continue
                visited.add(s)
                if differs(s):
                    return s, trail
                found = walk(s, trail + [s])
                if found:
                    return found
            return None

        found = walk(self.slug, [])
        if found:
            return found[0], ", ".join(found[1])
        candidates = sorted(s for s in m_ic if s not in k) or sorted(s for s in k if differs(s))
        return (candidates[0] if candidates else None), None

    def _indirect(self, manifest, m_ic, k_ic, check_notes):
        if m_ic is None:
            dep = None
            cause = "the record predates indirect dependency hashes"
        else:
            dep, path = self._indirect_dep(m_ic, k_ic)
            if path is None:
                cause = f"{dep}, no longer reached, changed its code since the record"
            else:
                cause = f"{dep}, reached through {path}, changed its code since the record"
        print(f"{self.cid}: {cause}; running its committed tests", file=sys.stderr)
        report = self.deps("verifier-orchestrator").verify(self.cid, self.repo_root, mutate=False)
        if _get(report, "overall") == "pass":
            return self._refresh(manifest, "indirect dependency code differs")
        failing = _failing(report)
        if _all_env(report):
            self.miss_reason = (
                "indirect dependency code differs: tests fail in this environment "
                f"({_first_message(failing)})"
            )
            return self.result(blocked=True, block_reason="environment_failed", verification=report)
        what = f"{len(failing)} tests fail" if failing else "interface drift found"
        if self.reverify_only:
            self.miss_reason = f"indirect dependency code differs: {what}"
            return self.result(blocked=True, block_reason="reverify_refused")
        dep_name = dep if m_ic is not None else "the record predates indirect dependency hashes"
        line = f"{self.cid}: {what} after {dep_name} changed; regenerating"
        print(line, file=sys.stderr)
        self.notes = check_notes + [line]
        self.miss_reason = "indirect dependency code differs"
        return self._generate()

    # -- 2..5

    def _generate(self):
        bundle = self.deps("spec-bundle-assembler").assemble(self.cid, repo_root=self.repo_root, mode="cold")
        spec_bundle_hash = _get(self.key, "spec_bundle_hash")

        def on_attempt(attempt, generation_result, verification_report):
            try:
                self.deps("provenance-tracker").write_attempt_record(
                    self.cid, generation_result, verification_report, spec_bundle_hash, self.repo_root
                )
            except Exception:
                pass

        loop = self.deps("generation-loop").run_attempts(
            self.cid, bundle, self.repo_root, self.model,
            mode=self.mode, max_attempts=self.max_attempts,
            retry_feedback=self.retry_feedback, seed=self.seed,
            llm_backend=self.llm_backend,
            allow_unisolated_exec=self.allow_unisolated_exec,
            on_attempt=on_attempt,
        )
        license_scan = self.deps("license-scanner").scan(self.cid, self.repo_root)
        secret_scan = self.deps("secret-scanner").scan(self.repo_root)
        attempts = _get(loop, "attempts") or []
        generation_result = _get(loop, "generation_result")
        report = _get(loop, "verification_report")
        surface_report = _get(loop, "surface_report")
        if _get(generation_result, "files") and report is not None:
            inputs = self._inputs(
                generation_result, report, license_scan, secret_scan, len(attempts), attempts
            )
            self.deps("provenance-writer").write_provenance(self.cid, inputs, self.repo_root)
        fields = {
            "verification": report,
            "surface_report": surface_report,
            "attempts": attempts,
            "license_scan": license_scan,
            "secret_scan": secret_scan,
        }
        if _get(loop, "passed"):
            return self.result(**fields)
        outcome = _get(attempts[-1], "outcome") if attempts else None
        if outcome == "verification_failed":
            failing = _failing(report)
            if failing and all(_get(c, "failure_origin") == "test" for c in failing):
                block_reason = "test_authoring_failed"
            else:
                block_reason = "verification_failed"
        else:
            block_reason = _OUTCOME_REASONS.get(outcome, outcome)
        model_call_error = (
            _get(generation_result, "model_call_error") if block_reason == "model_call_error" else None
        )
        return self.result(
            blocked=True, block_reason=block_reason, model_call_error=model_call_error, **fields
        )


def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False, reverify_only=False,
):
    deps = _Deps(repo_root)
    sealed_key = deps("provenance-checker").current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key, reverify_only)
    run = _Run(
        deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
        max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps, reverify_only,
    )
    return run.execute()


# ---------------------------------------------------------------- CLI

_VALUE_FLAGS = (
    "--model", "--seed", "--retry-feedback", "--reauthor",
    "--max-attempts", "--mode", "--repo-root", "--format",
)
_BOOL_FLAGS = ("--allow-unisolated-exec", "--allow-gaps", "--reverify-only", "--all-stale")


class _UsageError(Exception):
    pass


def _parse(argv):
    if not argv or argv[0] != "generate":
        raise _UsageError("expected 'generate' as the first word")
    values = {}
    flags = set()
    ids = []
    i = 1
    while i < len(argv):
        tok = argv[i]
        if tok.startswith("-"):
            name, eq, val = tok.partition("=")
            if name in _VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(argv):
                        raise _UsageError(f"{name} needs a value")
                    i += 1
                    val = argv[i]
                values[name] = val
            elif name in _BOOL_FLAGS and not eq:
                flags.add(name)
            else:
                raise _UsageError(f"unknown argument {tok}")
        else:
            ids.append(tok)
        i += 1
    return values, flags, ids


def _all_components(root):
    ids = []
    for md in sorted((root / "specs" / "components").glob("*/component.md")):
        cid = _frontmatter(md).get("id")
        if cid:
            ids.append(cid)
    return sorted(ids)


def _validate(argv):
    values, flags, ids = _parse(argv)
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text, not {fmt}")
    reverify = "--reverify-only" in flags
    all_stale = "--all-stale" in flags
    if reverify:
        for name in ("--retry-feedback", "--max-attempts", "--mode"):
            if name in values:
                raise _UsageError(f"{name} configures generation and does not apply with --reverify-only")
        if "--allow-unisolated-exec" in flags:
            raise _UsageError("--allow-unisolated-exec configures generation and does not apply with --reverify-only")
        if ids and all_stale:
            raise _UsageError("--reverify-only takes <component-id>s or --all-stale, not both")
        if not ids and not all_stale:
            raise _UsageError("--reverify-only needs a <component-id> or --all-stale")
    else:
        if all_stale:
            raise _UsageError("--all-stale needs --reverify-only")
        if not ids:
            raise _UsageError("missing <component-id>")
        if len(ids) > 1:
            raise _UsageError("more than one <component-id> needs --reverify-only")
        if "--model" not in values:
            raise _UsageError("--model is required")
    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        raise _UsageError("--seed must be an integer")
    max_attempts = None
    if "--max-attempts" in values:
        try:
            max_attempts = int(values["--max-attempts"])
        except ValueError:
            raise _UsageError("--max-attempts must be an integer of at least 1")
        if max_attempts < 1:
            raise _UsageError("--max-attempts must be an integer of at least 1")
    mode = values.get("--mode")
    if mode is not None and mode not in ("single", "agentic"):
        raise _UsageError(f"--mode must be single or agentic, not {mode}")
    root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()

    if all_stale:
        ids = _all_components(root)
    else:
        for cid in ids:
            if not cid.startswith("comp-") or not (
                root / "specs" / "components" / _slug(cid) / "component.md"
            ).is_file():
                raise _UsageError(f"unknown component {cid}")

    toml_path = root / "hotdocs.toml"
    file_max = file_mode = None
    if toml_path.is_file():
        with open(toml_path, "rb") as fh:
            table = tomllib.load(fh).get("generate", {})
        if "max_attempts" in table:
            file_max = table["max_attempts"]
            if not isinstance(file_max, int) or isinstance(file_max, bool) or file_max < 1:
                raise _UsageError(f"{toml_path}: [generate] max_attempts must be an integer of at least 1")
        if "mode" in table:
            file_mode = table["mode"]
            if file_mode not in ("single", "agentic"):
                raise _UsageError(f"{toml_path}: [generate] mode must be single or agentic")
    if max_attempts is None:
        max_attempts = file_max if file_max is not None else 3
    if mode is None:
        mode = file_mode if file_mode is not None else "single"

    retry_feedback = values["--retry-feedback"].split(",") if "--retry-feedback" in values else None

    reauthor = None
    if "--reauthor" in values:
        reauthor = [part.strip() for part in values["--reauthor"].split(",")]
        if any(part == "" for part in reauthor):
            raise _UsageError("--reauthor needs criterion ids")
        for cid in ids:
            slug = _slug(cid)
            if _frontmatter(root / "specs" / "components" / slug / "component.md").get("sealed") is True:
                raise _UsageError(f"--reauthor does not apply to sealed {cid}")
            known = _criteria_of_kind(root, slug, "generated-test")
            for criterion_id in reauthor:
                if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id) or criterion_id not in known:
                    raise _UsageError(f"{criterion_id} is not a generated-test criterion of {cid}")

    return {
        "format": fmt,
        "reverify": reverify,
        "all_stale": all_stale,
        "ids": ids,
        "model": values.get("--model"),
        "seed": seed,
        "max_attempts": max_attempts,
        "mode": mode,
        "retry_feedback": retry_feedback,
        "reauthor": reauthor,
        "allow_unisolated_exec": "--allow-unisolated-exec" in flags,
        "allow_gaps": "--allow-gaps" in flags,
        "root": root,
    }


def _text_lines(r, reverify_only):
    cid = _get(r, "component_id")
    block_reason = _get(r, "block_reason")
    if _get(r, "provenance_hit"):
        status = "provenance hit"
    elif _get(r, "reverified"):
        status = "reverified"
    elif _get(r, "blocked"):
        status = block_reason
    else:
        status = "passed"
    lines = [f"{cid}: {status}"]
    if reverify_only and block_reason == "reverify_refused":
        lines.append(f"miss: {_get(r, 'miss_reason')}")
        lines.append(f"run hotdocs generate {cid} to regenerate it")
    for attempt in _get(r, "attempts") or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = _get(r, "license_scan")
    secret_scan = _get(r, "secret_scan")
    lines.append(f"license_scan blocked: {json.dumps(to_json(_get(license_scan, 'blocked')))}")
    lines.append(f"secret_scan flagged: {json.dumps(to_json(_get(secret_scan, 'flagged')))}")
    mce = _get(r, "model_call_error")
    if mce:
        lines.append(f"model_call_error: {_get(mce, 'category')}: {_get(mce, 'message')}")
    if block_reason == "surface_check_failed":
        for finding in _get(_get(r, "surface_report"), "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = _get(r, "verification")
    if block_reason in ("test_authoring_failed", "verification_failed", "reverify_failed"):
        for c in _failing(report):
            detail = _get(c, "failure_detail")
            lines.append(f"{_get(c, 'id')}: {_get(detail, 'message')}")
            for name in ("expected", "actual"):
                if _has(detail, name):
                    lines.append(f"  {name}: {repr(_get(detail, name))[:300]}")
        for finding in _get(report, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if block_reason == "spec_contradiction":
        for c in _get(r, "contradictions") or []:
            lines.append(f"{_get(c, 'criterion_id')}: contradiction: {_get(c, 'missing')}")
    mutation_error = _get(report, "mutation_error")
    if mutation_error:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
            f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}"
        )
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")
    if license_scan is not None and _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    for path in _get(r, "removed_tests") or []:
        lines.append(f"removed {path}")
    for note in _get(r, "notes") or []:
        lines.append(f"note: {note}")
    return lines


def _print(result, fmt, reverify_only):
    if fmt == "json":
        print(json.dumps(to_json(result)))
    else:
        print("\n".join(_text_lines(result, reverify_only)))


def _is_precondition(exc):
    return type(exc).__name__ == "PreconditionFailure"


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        opts = _validate(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2

    root = opts["root"]
    if not opts["reverify"]:
        cid = opts["ids"][0]
        try:
            result = run_component_gates(
                cid, root, opts["model"], seed=opts["seed"],
                retry_feedback=opts["retry_feedback"],
                max_attempts=opts["max_attempts"], mode=opts["mode"],
                allow_unisolated_exec=opts["allow_unisolated_exec"],
                reauthor=opts["reauthor"], allow_gaps=opts["allow_gaps"],
            )
        except Exception as exc:
            if _is_precondition(exc):
                print(f"generate: {cid}: {exc}", file=sys.stderr)
                return 1
            raise
        _print(result, opts["format"], False)
        return 1 if _get(result, "blocked") else 0

    reverified = blocked = current = 0
    for cid in opts["ids"]:
        try:
            result = run_component_gates(
                cid, root, opts["model"], seed=opts["seed"],
                reauthor=opts["reauthor"], allow_gaps=opts["allow_gaps"],
                reverify_only=True,
            )
        except Exception as exc:
            if _is_precondition(exc):
                print(f"generate: {cid}: {exc}", file=sys.stderr)
                blocked += 1
                continue
            raise
        if _get(result, "blocked"):
            blocked += 1
        elif _get(result, "provenance_hit"):
            current += 1
            if opts["all_stale"]:
                continue
        else:
            reverified += 1
        _print(result, opts["format"], True)
    if opts["all_stale"]:
        print(f"reverify-only: {reverified} reverified, {blocked} blocked, {current} current")
    return 1 if blocked else 0
