"""fcontext research — a citable research library inside .fcontext/_research/.

Layout:
  .fcontext/_research/
    _index/catalog.md      every project and document, one line each (generated)
    _index/graph.json      documents, citations, backlinks, external sources (generated)
    _index/sources.md      shared bibliography: every external URL and who cites it (generated)
    _methods/<id>/         workspace research methods (see methods.py)
    _sessions/<sid>/       sessions that present research (see sessions.py)
    <project>/README.md    the project's abstract: frontmatter (id, title, method, status, question, refs …)
    <project>/research/    the project's documents and collected material

Documents cite each other like papers:
  [[project]]  [[project/research/doc]]  [[project/research/doc#Heading]]  [[topic/<name>]]
Ordinary Markdown links to .md files count too; URLs go to the shared bibliography.
Topics (.fcontext/_topics/*.md) take part in the graph as `topic/<name>`.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"_index", "node_modules", ".git"}

WIKI = re.compile(r"\[\[([^\]|#]+?)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")
MDLINK = re.compile(r"(?<!!)\[([^\]]*)\]\(<?([^)\s>]+)>?\)")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
URL = re.compile(r"https?://[^\s)>\]\"'`|]+")
URL_TRAIL = ".,;:）)"


# ── paths ─────────────────────────────────────────────────────────────────────


def research_dir(root: Path) -> Path:
    return root / ".fcontext" / "_research"


# ── frontmatter (small YAML subset: scalars, inline lists, block lists, one-level maps) ──


def _scalar(v: str):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    return v


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Split a Markdown document into (frontmatter dict, body)."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    meta: dict = {}
    key = None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            if key is None:
                continue
            s = line.strip()
            if s.startswith("- "):
                if not isinstance(meta[key], list):
                    meta[key] = []
                meta[key].append(_scalar(s[2:]))
            elif ":" in s:
                if not isinstance(meta[key], dict):
                    meta[key] = {}
                k, _, v = s.partition(":")
                meta[key][k.strip()] = _scalar(v)
            continue
        if line.startswith("- ") and key is not None:
            if not isinstance(meta[key], list):
                meta[key] = []
            meta[key].append(_scalar(line[2:]))
            continue
        if ":" in line:
            k, _, v = line.partition(":")
            key = k.strip()
            meta[key] = _scalar(v) if v.strip() else ""
    return meta, text[end + 4:].lstrip("\n")


def _fmt(v) -> str:
    s = str(v)
    if s == "" or s[0] in "[{'\"#&*!|>%@`-" or ": " in s or s.strip() != s:
        return json.dumps(s, ensure_ascii=False)
    return s


def dump_frontmatter(meta: dict, body: str) -> str:
    lines = []
    for k, v in meta.items():
        if isinstance(v, list):
            lines.append(f"{k}: []" if not v else f"{k}:")
            lines += [f"  - {_fmt(x)}" for x in v]
        elif isinstance(v, dict):
            lines.append(f"{k}:")
            lines += [f"  {kk}: {_fmt(vv)}" for kk, vv in v.items()]
        else:
            lines.append(f"{k}: {_fmt(v)}")
    return "---\n" + "\n".join(lines) + "\n---\n\n" + body.lstrip("\n")


def read_doc(path: Path) -> tuple[dict, str]:
    return parse_frontmatter(path.read_text(encoding="utf-8"))


# ── library model ─────────────────────────────────────────────────────────────


def projects(root: Path) -> list[Path]:
    base = research_dir(root)
    if not base.is_dir():
        return []
    return sorted(d for d in base.iterdir() if d.is_dir() and not d.name.startswith(("_", ".")))


def _title(meta: dict, body: str, fallback: str) -> str:
    if meta.get("title"):
        return str(meta["title"])
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _summary(meta: dict, body: str) -> str:
    if meta.get("summary"):
        return str(meta["summary"])
    fence = False
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s or s[0] in "#!|<>" or s.startswith(("- ", "* ", "---")):
            continue
        s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s).replace("**", "")
        return s[:140] + ("…" if len(s) > 140 else "")
    return ""


def _doc_files(root: Path) -> list[tuple[str, str, Path]]:
    """(doc id, owner, file) for every document in the library, sessions and topics."""
    out = []
    for p in projects(root):
        for f in sorted(p.rglob("*.md")):
            rel = f.relative_to(p)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            r = rel.with_suffix("").as_posix()
            out.append((p.name if r == "README" else f"{p.name}/{r}", p.name, f))
    sess = research_dir(root) / "_sessions"
    if sess.is_dir():
        for f in sorted(sess.rglob("*.md")):
            out.append((f"session/{f.relative_to(sess).with_suffix('').as_posix()}", "_sessions", f))
    topics = root / ".fcontext" / "_topics"
    if topics.is_dir():
        for f in sorted(topics.glob("*.md")):
            out.append((f"topic/{f.stem}", "_topics", f))
    return out


def build(root: Path) -> dict:
    """Read every document and resolve citations, backlinks and external sources."""
    docs: dict[str, dict] = {}
    by_path: dict[Path, str] = {}
    for did, owner, f in _doc_files(root):
        raw = f.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        docs[did] = {
            "project": owner,
            "path": f.relative_to(root).as_posix(),
            "title": _title(meta, body, f.stem),
            "summary": _summary(meta, body),
            "headings": [l.lstrip("#").strip() for l in body.splitlines() if re.match(r"#{1,3} ", l)][:40],
            "_text": body,
            "_file": f,
            "_meta": meta,
            "_off": len(raw.splitlines()) - len(body.splitlines()),
        }
        by_path[f.resolve()] = did
    ids = set(docs)

    def resolve(target: str) -> str | None:
        t = target.strip()
        t = (t[:-3] if t.endswith(".md") else t).strip("/")
        if t in ids:
            return t
        hits = [i for i in ids if i.endswith("/" + t)]
        return hits[0] if len(hits) == 1 else None

    sources: dict[str, dict] = {}
    for did, d in docs.items():
        out, broken, urls = [], [], []
        text = CODE.sub(" ", d["_text"])  # examples in code are not citations
        refs = d["_meta"].get("refs") or []
        for r in refs if isinstance(refs, list) else [refs]:
            hit = resolve(str(r))
            (out if hit else broken).append(hit or str(r))
        for m in WIKI.finditer(text):
            hit = resolve(m.group(1))
            (out if hit else broken).append(hit or m.group(1))
        for m in MDLINK.finditer(text):
            label, href = m.group(1), m.group(2)
            if href.startswith(("http://", "https://")):
                urls.append((href, label))
            elif href.split("#")[0].endswith(".md"):
                tgt = (d["_file"].parent / href.split("#")[0]).resolve()
                if tgt in by_path:
                    out.append(by_path[tgt])
        linked = {u for u, _ in urls}
        urls += [(u.rstrip(URL_TRAIL), "") for u in URL.findall(text) if u.rstrip(URL_TRAIL) not in linked]
        d["out"] = sorted({o for o in out if o != did})
        d["broken"] = sorted(set(broken))
        d["urls"] = sorted({u for u, _ in urls})
        for u, label in urls:
            s = sources.setdefault(u, {"label": "", "cited_by": []})
            if label and not s["label"]:
                s["label"] = label
            if did not in s["cited_by"]:
                s["cited_by"].append(did)
    for d in docs.values():
        d["backlinks"] = []
    for did, d in docs.items():
        for o in d["out"]:
            docs[o]["backlinks"].append(did)
    return {"docs": docs, "sources": sources}


# ── index ─────────────────────────────────────────────────────────────────────


def _cell(s) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def write_index(root: Path, ix: dict) -> dict:
    out = research_dir(root) / "_index"
    out.mkdir(parents=True, exist_ok=True)
    docs, sources = ix["docs"], ix["sources"]
    today = dt.date.today().isoformat()
    n_links = sum(len(d["out"]) for d in docs.values())
    projs = projects(root)
    lines = [
        "# Research library (generated by `fcontext research lib index` — do not edit)", "",
        f"Updated {today} · {len(projs)} projects · {len(docs)} documents · {n_links} citations · {len(sources)} external sources", "",
        "| Project | Method | Status | Question / summary |", "|---|---|---|---|",
    ]
    for p in projs:
        m = docs.get(p.name, {}).get("_meta", {})
        q = m.get("question") or docs.get(p.name, {}).get("summary", "")
        lines.append(f"| [[{p.name}]] {_cell(m.get('title') or p.name)} | {_cell(m.get('method') or m.get('kind') or '')} | {_cell(m.get('status', ''))} | {_cell(q)} |")
    groups = [(p.name, p.name) for p in projs] + [("_sessions", "Sessions"), ("_topics", "Topics")]
    for owner, heading in groups:
        pdocs = [(i, d) for i, d in docs.items() if d["project"] == owner]
        if not pdocs:
            continue
        lines += ["", f"## {heading}", "", "| Document | Title | Summary | cites / cited by / sources |", "|---|---|---|---|"]
        for i, d in pdocs:
            lines.append(f"| `{i}` | {_cell(d['title'])} | {_cell(d['summary'])} | {len(d['out'])} / {len(d['backlinks'])} / {len(d['urls'])} |")
    (out / "catalog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    src = ["# External sources (generated by `fcontext research lib index` — do not edit)", "", "| Source | Cited by |", "|---|---|"]
    for u, s in sorted(sources.items(), key=lambda kv: (-len(kv[1]["cited_by"]), kv[0])):
        more = " …" if len(s["cited_by"]) > 6 else ""
        src.append(f"| [{_cell(s['label'] or u)}]({u}) | " + ", ".join(f"`{c}`" for c in s["cited_by"][:6]) + more + " |")
    (out / "sources.md").write_text("\n".join(src) + "\n", encoding="utf-8")

    graph = {
        "generated": today,
        "docs": {i: {k: v for k, v in d.items() if not k.startswith("_")} for i, d in docs.items()},
        "sources": sources,
    }
    (out / "graph.json").write_text(json.dumps(graph, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"projects": len(projs), "docs": len(docs), "links": n_links, "sources": len(sources),
            "broken": sum(len(d["broken"]) for d in docs.values())}


def reindex(root: Path) -> dict:
    st = write_index(root, build(root))
    print(f"  ✓ index: {st['projects']} projects · {st['docs']} docs · {st['links']} citations · "
          f"{st['sources']} sources" + (f" · {st['broken']} broken" if st["broken"] else ""))
    return st


# ── lib commands ──────────────────────────────────────────────────────────────


def lib_index(root: Path) -> int:
    ix = build(root)
    st = write_index(root, ix)
    print(f"  ✓ .fcontext/_research/_index: {st['projects']} projects · {st['docs']} docs · "
          f"{st['links']} citations · {st['sources']} sources")
    for d in ix["docs"].values():
        for b in d["broken"]:
            print(f"  ✗ {d['path']}: broken citation [[{b}]]")
    return 0


def search(ix: dict, query: str, limit: int = 10) -> list[tuple[float, str, list[tuple[int, str]]]]:
    terms = [t.lower() for t in query.split()]
    results = []
    for did, d in ix["docs"].items():
        title, heads, text, low_id = d["title"].lower(), " ".join(d["headings"]).lower(), d["_text"].lower(), did.lower()
        score = 0.0
        for t in terms:
            c = text.count(t)
            if not c and t not in title and t not in low_id:
                score = 0
                break
            score += 5 * (t in title) + 3 * (t in heads) + 2 * (t in low_id) + min(c, 10) * 0.3
        if score <= 0:
            continue
        hits = []
        for n, line in enumerate(d["_text"].splitlines(), 1):
            if any(t in line.lower() for t in terms):
                hits.append((n + d["_off"], line.strip()[:120]))
                if len(hits) == 2:
                    break
        results.append((score + 0.2 * len(d["backlinks"]), did, hits))
    return sorted(results, key=lambda r: -r[0])[:limit]


def lib_search(root: Path, words: list[str], limit: int = 10) -> int:
    ix = build(root)
    res = search(ix, " ".join(words), limit)
    if not res:
        print("  (no match)")
        return 1
    for _, did, hits in res:
        d = ix["docs"][did]
        print(f"  {did}  — {d['title']}   [{len(d['backlinks'])} cited-by]")
        for n, line in hits:
            print(f"      {d['path']}:{n}: {line}")
    return 0


def lib_show(root: Path, ident: str) -> int:
    ix = build(root)
    docs = ix["docs"]
    t = ident.strip("[]")
    names = {p.name for p in projects(root)}
    if t in names:
        d = docs.get(t, {"title": t, "_meta": {}})
        print(f"  {t} — {d['title']}")
        for k, v in d["_meta"].items():
            if k not in ("id", "title"):
                print(f"    {k}: {v}")
        pd = {i: x for i, x in docs.items() if x["project"] == t}
        cites = sorted({o for x in pd.values() for o in x["out"] if docs[o]["project"] != t})
        cited = sorted({b for x in pd.values() for b in x["backlinks"] if docs[b]["project"] != t})
        print(f"    docs ({len(pd)}):")
        for i, x in pd.items():
            print(f"      {i} — {x['title']}")
        print("    cites → " + (", ".join(cites) or "—"))
        print("    cited by ← " + (", ".join(cited) or "—"))
        return 0
    hits = [i for i in docs if i == t or i.endswith("/" + t)]
    if len(hits) != 1:
        print(f"  error: '{t}' matches {len(hits)} documents" + (": " + ", ".join(hits[:8]) if hits else ""), file=sys.stderr)
        return 1
    d = docs[hits[0]]
    print(f"  {hits[0]} — {d['title']}\n    path: {d['path']}\n    summary: {d['summary']}")
    print("    headings: " + " · ".join(d["headings"][:12]))
    print("    cites → " + (", ".join(d["out"]) or "—"))
    print("    cited by ← " + (", ".join(d["backlinks"]) or "—"))
    if d["broken"]:
        print("    broken: " + ", ".join(d["broken"]))
    print(f"    external sources: {len(d['urls'])}" + "".join("\n      " + u for u in d["urls"][:10]))
    return 0


def _slug(name: str) -> str:
    return re.sub(r"[^\w一-鿿]+", "-", name.lower()).strip("-") or "ref"


def lib_import(root: Path, src_dir: str, pid: str | None = None, title: str | None = None, index: bool = True) -> int:
    """Move existing material into .fcontext/_research/<id>/research/ — research never lives outside the library."""
    src = Path(src_dir).resolve()
    if not src.is_dir():
        print(f"  error: {src_dir} is not a directory", file=sys.stderr)
        return 1
    base = research_dir(root).resolve()
    if base == src or base in src.parents:
        print(f"  error: {src_dir} is already inside .fcontext/_research/", file=sys.stderr)
        return 1
    pid = pid or _slug(src.name)
    d = research_dir(root) / pid
    dest = d / "research"
    if dest.exists():
        print(f"  error: {dest.relative_to(root)} already exists", file=sys.stderr)
        return 1
    d.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    for junk in dest.rglob(".DS_Store"):
        junk.unlink()
    n = len(list(dest.rglob("*.md")))
    meta, _ = read_doc(d / "README.md") if (d / "README.md").exists() else ({}, "")
    meta.update({
        "id": pid, "title": title or meta.get("title") or src.name, "kind": "reference",
        "status": meta.get("status") or "imported", "created": meta.get("created") or dt.date.today().isoformat(),
        "imported_from": src.relative_to(root.resolve()).as_posix() if root.resolve() in src.parents else str(src),
    })
    body = (f"# {meta['title']}\n\nReference material imported with `fcontext research lib import` "
            f"from `{meta['imported_from']}` into `research/`.\n\n{n} Markdown documents. "
            f"Cite as `[[{pid}]]` or `[[{pid}/research/<doc>]]`.\n")
    (d / "README.md").write_text(dump_frontmatter(meta, body), encoding="utf-8")
    print(f"  ✓ {src_dir} → {dest.relative_to(root)}  ({n} docs)")
    if index:
        reindex(root)
    return 0


# ── check (lint) ──────────────────────────────────────────────────────────────


def check(root: Path, targets: list[str] | None = None) -> int:
    """Broken citations, the project's method checks, and zh/en structure alignment."""
    from .methods import load_method

    base = research_dir(root)
    ix = build(root)
    scope = [Path(t).resolve() for t in (targets or [str(base)])]

    def in_scope(f: Path) -> bool:
        f = f.resolve()
        return any(f == s or s in f.parents for s in scope)

    issues: list[str] = []
    for d in ix["docs"].values():
        if in_scope(d["_file"]):
            issues += [f"{d['path']}: broken citation [[{b}]]" for b in d["broken"]]
    for p in projects(root):
        meta = ix["docs"].get(p.name, {}).get("_meta", {})
        method = load_method(root, meta["method"]) if meta.get("method") else None
        for f in sorted(p.rglob("*.md")):
            if in_scope(f):
                issues += _check_file(root, p, f, method)
    for line in issues:
        print("  " + line)
    files = [d for d in ix["docs"].values() if in_scope(d["_file"])]
    print(f"  {'✓' if not issues else '✗'} {len(files)} files, {len(issues)} issues")
    return 1 if issues else 0


def _check_file(root: Path, project: Path, f: Path, method: dict | None) -> list[str]:
    rel = f.relative_to(project).as_posix()
    show = f.relative_to(root).as_posix()
    lines = f.read_text(encoding="utf-8").splitlines()
    lang = "en" if f.name.endswith(".en.md") else "zh"
    issues = []
    checks = (method or {}).get("checks", {})
    skip = checks.get("skip", [])
    if not any(Path(rel).match(g) for g in skip):
        for w in checks.get("banned_words", {}).get(lang, []):
            pat = re.compile(rf"\b{re.escape(w)}\b" if lang == "en" else re.escape(w), re.I)
            for i, line in enumerate(lines, 1):
                bare = re.sub(r'"[^"]*"|“[^”]*”|「[^」]*」', "", line)  # quoted examples are fine
                if not line.lstrip().startswith(">") and pat.search(bare):
                    issues.append(f"{show}:{i}: wording — avoid '{w}'")
        for rule in checks.get("headings", []):
            if Path(rel).match(rule["glob"]):
                heads = [l[3:].strip() for l in lines if l.startswith("## ")]
                for want in rule.get(lang, []):
                    if not any(h.startswith(want) for h in heads):
                        issues.append(f"{show}: missing heading '## {want}'")
        for rule in checks.get("lines", []):
            if not Path(rel).match(rule.get("glob", "*.md")):
                continue
            when = re.compile(rule["when"])
            need = re.compile(rule["require"]) if rule.get("require") else None
            for i, line in enumerate(lines, 1):
                if when.search(line) and (need is None or not need.search(line)):
                    issues.append(f"{show}:{i}: {rule['message']}")
    if lang == "en":
        zh = f.with_name(f.name[:-6] + ".md")
        if zh.exists():
            zl = zh.read_text(encoding="utf-8").splitlines()
            rows = lambda ls: sum(1 for l in ls if l.startswith("|"))
            heads = lambda ls: sum(1 for l in ls if l.startswith("#"))
            if len(zl) != len(lines):
                issues.append(f"{show}: {len(lines)} lines vs {len(zl)} in {zh.name}")
            if rows(zl) != rows(lines):
                issues.append(f"{show}: {rows(lines)} table rows vs {rows(zl)} in {zh.name}")
            if heads(zl) != heads(lines):
                issues.append(f"{show}: {heads(lines)} headings vs {heads(zl)} in {zh.name}")
    return issues
