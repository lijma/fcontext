"""fcontext research methods — pluggable, layered method packs.

A method pack is a directory:
  METHOD.md      frontmatter (id, name, summary, when, not_when, maturity, version, extends) + the method itself
  checks.json    optional declarative checks used by `fcontext research lib check`
  templates/     files copied into a new project's research/ folder

Packs are discovered at run time from four layers (first match wins):
  1. workspace    .fcontext/_research/_methods/<id>/
  2. user         ~/.fcontext/_research/_methods/<id>/      ($FCONTEXT_HOME overrides ~/.fcontext)
  3. experience   .fcontext/_experiences/<pack>/_research/_methods/<id>/
  4. built-in     shipped with fcontext

`extends: <id>` inherits the parent's templates and checks; the child only states what differs.
A pack may extend the same id from a lower layer, e.g. a workspace `evidence-benchmarking` that adds local rules.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

from .research import dump_frontmatter, read_doc, reindex, research_dir

BUILTIN_DIR = Path(__file__).parent / "builtin_methods"
LAYERS = ("workspace", "user", "experience", "built-in")


def user_home() -> Path:
    return Path(os.environ.get("FCONTEXT_HOME") or Path.home() / ".fcontext")


def _layer_dirs(root: Path) -> list[tuple[str, Path]]:
    dirs = [("workspace", research_dir(root) / "_methods"), ("user", user_home() / "_research" / "_methods")]
    exp = root / ".fcontext" / "_experiences"
    if exp.is_dir():
        dirs += [("experience", d / "_research" / "_methods") for d in sorted(exp.iterdir()) if d.is_dir()]
    dirs.append(("built-in", BUILTIN_DIR))
    return dirs


def _candidates(root: Path, method_id: str) -> list[tuple[str, Path]]:
    return [(layer, d / method_id) for layer, d in _layer_dirs(root) if (d / method_id / "METHOD.md").is_file()]


def _merge_checks(base: dict, extra: dict) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in base.items()}
    for k, v in extra.items():
        if isinstance(v, dict):
            tgt = out.setdefault(k, {})
            for lang, words in v.items():
                tgt[lang] = list(tgt.get(lang, [])) + list(words)
        else:
            out[k] = list(out.get(k, [])) + list(v)
    return out


def load_method(root: Path, method_id: str, _below: Path | None = None, _depth: int = 0) -> dict | None:
    """Resolve a method by id through the layers, following `extends`."""
    cands = _candidates(root, method_id)
    if _below is not None:
        idx = [p for _, p in cands].index(_below)
        cands = cands[idx + 1:]
    if not cands or _depth > 8:
        return None
    layer, path = cands[0]
    meta, body = read_doc(path / "METHOD.md")
    checks = json.loads((path / "checks.json").read_text(encoding="utf-8")) if (path / "checks.json").is_file() else {}
    templates = {}
    parent = None
    ext = meta.get("extends")
    if ext:
        parent = load_method(root, ext, path if ext == method_id else None, _depth + 1)
        if parent is None:
            print(f"  warning: method '{method_id}' extends '{ext}', which was not found", file=sys.stderr)
        else:
            templates.update(parent["templates"])
            checks = _merge_checks(parent["checks"], checks)
    tdir = path / "templates"
    if tdir.is_dir():
        templates.update({f.relative_to(tdir).as_posix(): f for f in sorted(tdir.rglob("*")) if f.is_file()})
    return {
        "id": method_id, "name": meta.get("name") or method_id, "meta": meta, "body": body,
        "layer": layer, "path": path, "parent": parent, "templates": templates, "checks": checks,
    }


def all_methods(root: Path) -> list[dict]:
    seen, out = set(), []
    for _, d in _layer_dirs(root):
        if not d.is_dir():
            continue
        for m in sorted(d.iterdir()):
            if (m / "METHOD.md").is_file() and m.name not in seen:
                seen.add(m.name)
                out.append(load_method(root, m.name))
    return out


# ── commands ──────────────────────────────────────────────────────────────────


def method_list(root: Path) -> int:
    ms = all_methods(root)
    if not ms:
        print("  (no methods)")
        return 0
    for m in ms:
        meta = m["meta"]
        ext = f"  extends {meta['extends']}" if meta.get("extends") else ""
        print(f"  {m['id']:<28} {m['layer']:<10} {meta.get('maturity', '')}{ext}")
        print(f"      {m['name']} — {meta.get('summary', '')}")
        for label, key in (("use when", "when"), ("not for", "not_when")):
            vals = meta.get(key) or []
            if vals:
                print(f"      {label}: " + "; ".join(vals if isinstance(vals, list) else [vals]))
    return 0


def method_show(root: Path, method_id: str) -> int:
    m = load_method(root, method_id)
    if m is None:
        print(f"  error: method '{method_id}' not found (see `fcontext research method list`)", file=sys.stderr)
        return 1
    chain, cur = [], m
    while cur:
        chain.append(f"{cur['id']} ({cur['layer']}: {cur['path']})")
        cur = cur["parent"]
    print(f"  {m['id']} — {m['name']}")
    print("  resolved from: " + "  ←  ".join(chain))
    print("  templates: " + (", ".join(m["templates"]) or "—"))
    print("  checks: " + (", ".join(f"{k}" for k in m["checks"]) or "—"))
    print()
    for line in m["body"].splitlines():
        print("  " + line)
    return 0


METHOD_SKELETON = """\
# {name}

## Idea
(One paragraph: what this method believes and why it works.)

## Theory and sources
(Where it comes from: books, papers, practices. Cite with URLs or `[[project/doc]]`.)

## Steps
1. …

## Outputs
(Files the steps produce, with fixed headings if they are parsed.)

## Quality checks
(What `checks.json` enforces, and what a reviewer should still look at.)

## Pitfalls
(Add one line after every real use.)
"""


def method_new(root: Path, method_id: str, extends: str | None = None, user: bool = False,
               name: str | None = None, summary: str = "") -> int:
    base = (user_home() / "_research" / "_methods") if user else (research_dir(root) / "_methods")
    path = base / method_id
    if (path / "METHOD.md").exists():
        print(f"  error: {path} already exists", file=sys.stderr)
        return 1
    if extends and load_method(root, extends) is None:
        print(f"  error: cannot extend '{extends}': not found", file=sys.stderr)
        return 1
    (path / "templates").mkdir(parents=True, exist_ok=True)
    meta = {
        "id": method_id, "name": name or method_id, "summary": summary,
        "when": [], "not_when": [], "maturity": "draft", "version": "0.1",
        "created": dt.date.today().isoformat(),
    }
    if extends:
        meta["extends"] = extends
    (path / "METHOD.md").write_text(dump_frontmatter(meta, METHOD_SKELETON.format(name=meta["name"])), encoding="utf-8")
    (path / "checks.json").write_text("{}\n", encoding="utf-8")
    print(f"  ✓ {path}  (METHOD.md, checks.json, templates/)")
    return 0


def method_promote(root: Path, method_id: str, force: bool = False) -> int:
    src = research_dir(root) / "_methods" / method_id
    if not (src / "METHOD.md").is_file():
        print(f"  error: no workspace method '{method_id}' in {src.parent}", file=sys.stderr)
        return 1
    dest = user_home() / "_research" / "_methods" / method_id
    if dest.exists():
        if not force:
            print(f"  error: {dest} already exists (use --force to replace)", file=sys.stderr)
            return 1
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest)
    print(f"  ✓ {method_id} → {dest}  (available in every workspace)")
    return 0


PROJECT_BODY = """\
# {title}

Research project. Like a paper: this README is the abstract, `research/` holds the body and collected material.
Method: `{method}` — read it with `fcontext research method show {method}`.

## Framing
- **Audience**:
- **Question**:
- **Output**:
- **Decided** (with source):
- **Open**:

## Builds on
(Existing research found with `fcontext research lib search`, cited as `[[id]]`, and which part is used.)

## Log
- {date} project started with method `{method}`.
"""


def method_start(root: Path, method_id: str, project: str, title: str | None = None) -> int:
    m = load_method(root, method_id)
    if m is None:
        print(f"  error: method '{method_id}' not found (see `fcontext research method list`)", file=sys.stderr)
        return 1
    d = research_dir(root) / project
    if (d / "README.md").exists():
        print(f"  error: research project '{project}' already exists", file=sys.stderr)
        return 1
    today = dt.date.today().isoformat()
    meta = {
        "id": project, "title": title or project, "method": method_id, "status": "framing",
        "created": today, "audience": "", "question": "", "tags": [], "refs": [],
    }
    (d / "research").mkdir(parents=True, exist_ok=True)
    (d / "README.md").write_text(
        dump_frontmatter(meta, PROJECT_BODY.format(title=meta["title"], method=method_id, date=today)), encoding="utf-8")
    print(f"  ✓ {d.relative_to(root)}  (method {method_id}, {m['layer']})")
    for rel, src in m["templates"].items():
        target = d / "research" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(src.read_text(encoding="utf-8").replace("{project}", project).replace("{date}", today),
                          encoding="utf-8")
        print(f"    + research/{rel}")
    reindex(root)
    return 0
