"""fcontext research sessions — present research to people.

A session draws on one or more research projects:
  .fcontext/_research/_sessions/<sid>/
    session.md     frontmatter: id, title, status, audience, projects, research (doc ids shown as sources),
                   fdesign (project, locales)
    outline.md     page-by-page outline, confirmed with the owner (✅ 🟡 ⬜)
    data/*.json    narrative content; text leaves are {"zh": …, "en": …} (keys follow fdesign.locales)

Content stays in .fcontext; the look stays in the fdesign project. `fcontext research session build <sid>` writes:
  .fdesign/projects/<p>/build/data/fres-<sid>.js         window.FRES.sessions[sid] = {meta, data, research}
  .fdesign/projects/<p>/build/locale/<file>.json         keys "<sid>.…" merged; other keys untouched
  .fdesign/projects/<p>/build/research/<slug>(.en).html  cited research documents as readable pages
"""

from __future__ import annotations

import datetime as dt
import html
import json
import sys
from pathlib import Path

from .research import build, dump_frontmatter, read_doc, reindex, research_dir

DEFAULT_LOCALES = {"zh": "zh_CN", "en": "en"}

PAGE = """<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<link rel="stylesheet" href="../tokens/tokens.css">
<style>body{{margin:0;font-family:var(--fontFamily-sans, system-ui);color:var(--color-text, #222)}}
main{{max-width:980px;margin:0 auto;padding:32px 20px 80px}}table{{border-collapse:collapse;display:block;overflow-x:auto}}
th,td{{border:1px solid var(--color-border, #ddd);padding:6px 8px;text-align:left;vertical-align:top}}pre{{overflow-x:auto}}</style>
</head><body><main>{body}</main></body></html>"""

SESSION_BODY = """\
# {title}

Session material. Content lives here; the look lives in the fdesign project named in `fdesign.project`.

- `outline.md` — page-by-page outline, confirmed with the owner (✅ 🟡 ⬜).
- `data/*.json` — narrative content; text leaves are `{{"zh": "…", "en": "…"}}`.
- `research` (frontmatter) — document ids the pages open as sources, e.g. `my-project/research/T1`.
- Build: `fcontext research session build {sid}`.

## Log
- {date} session created.
"""

OUTLINE = """\
# {title} — outline ({date})

Audience:
Status: ✅ confirmed · 🟡 draft · ⬜ skeleton

---

## 1. Opening 🟡
**The question today**:
**What people take away**:

## 2. …
"""


def sessions_dir(root: Path) -> Path:
    return research_dir(root) / "_sessions"


def _md(text: str) -> str:
    try:
        import markdown
    except ImportError:
        return "<pre>" + html.escape(text) + "</pre>"
    return markdown.markdown(text, extensions=["tables", "fenced_code"])


def session_new(root: Path, sid: str, title: str | None = None, fdesign: str | None = None,
                projects: list[str] | None = None) -> int:
    d = sessions_dir(root) / sid
    if (d / "session.md").exists():
        print(f"  error: session '{sid}' already exists", file=sys.stderr)
        return 1
    missing = [p for p in projects or [] if not (research_dir(root) / p).is_dir()]
    if missing:
        print(f"  error: unknown research project(s): {', '.join(missing)}", file=sys.stderr)
        return 1
    (d / "data").mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    meta = {
        "id": sid, "title": title or sid, "status": "outline", "created": today, "audience": "",
        "projects": list(projects or []), "research": [],
        "fdesign": {"project": fdesign or "", "locales": "zh:zh_CN, en:en"},
    }
    (d / "session.md").write_text(
        dump_frontmatter(meta, SESSION_BODY.format(title=meta["title"], sid=sid, date=today)), encoding="utf-8")
    (d / "outline.md").write_text(OUTLINE.format(title=meta["title"], date=today), encoding="utf-8")
    print(f"  ✓ {d.relative_to(root)}  (session.md, outline.md, data/)")
    if not fdesign:
        print("  next: set fdesign.project in session.md once the fdesign project exists")
    reindex(root)
    return 0


def _fdesign_conf(meta: dict) -> tuple[str, dict]:
    fd = meta.get("fdesign") or {}
    if not isinstance(fd, dict):
        fd = {"project": fd}
    loc = fd.get("locales") or ""
    locales = dict(DEFAULT_LOCALES)
    if loc:
        locales = {}
        for part in str(loc).split(","):
            lang, _, fname = part.partition(":")
            locales[lang.strip()] = (fname or lang).strip()
    return fd.get("project") or "", locales


def session_list(root: Path) -> int:
    base = sessions_dir(root)
    rows = sorted(base.glob("*/session.md")) if base.is_dir() else []
    if not rows:
        print("  (no sessions — create one with `fcontext research session new <sid>`)")
        return 0
    for s in rows:
        meta, _ = read_doc(s)
        fproj, _ = _fdesign_conf(meta)
        n = len(list((s.parent / "data").glob("*.json")))
        projs = ", ".join(meta.get("projects") or []) or "—"
        print(f"  {s.parent.name:<24} {meta.get('status', ''):<10} fdesign: {fproj or '—':<26} "
              f"data: {n} · projects: {projs} · {meta.get('title', '')}")
    return 0


def _convert(o, path, langs, cats):
    if isinstance(o, dict):
        if o and set(o) <= set(langs) and all(isinstance(v, str) for v in o.values()):
            k = ".".join(path)
            for lang in langs:
                cats[lang][k] = o.get(lang, "")
            return {"k": k, "t": o.get(langs[0], "")}
        return {kk: _convert(v, path + [kk], langs, cats) for kk, v in o.items()}
    if isinstance(o, list):
        return [_convert(v, path + [v["id"] if isinstance(v, dict) and isinstance(v.get("id"), str) else str(i)],
                         langs, cats) for i, v in enumerate(o)]
    return o


def session_build(root: Path, sid: str) -> int:
    d = sessions_dir(root) / sid
    if not (d / "session.md").is_file():
        print(f"  error: no session '{sid}'", file=sys.stderr)
        return 1
    meta, _ = read_doc(d / "session.md")
    fproj, locales = _fdesign_conf(meta)
    if not fproj:
        print(f"  error: set fdesign.project in {d.relative_to(root)}/session.md", file=sys.stderr)
        return 1
    out = root / ".fdesign" / "projects" / fproj / "build"
    if not out.parent.is_dir():
        print(f"  error: fdesign project '{fproj}' not found under .fdesign/projects/", file=sys.stderr)
        return 1
    langs = list(locales)
    cats: dict[str, dict] = {lang: {} for lang in langs}
    data = {f.stem: _convert(json.loads(f.read_text(encoding="utf-8")), [sid, f.stem], langs, cats)
            for f in sorted((d / "data").glob("*.json"))}

    ix = build(root)
    research, missing = {}, []
    (out / "research").mkdir(parents=True, exist_ok=True)
    for did in meta.get("research") or []:
        doc = ix["docs"].get(did)
        if doc is None:
            missing.append(did)
            continue
        slug = did.replace("/", "--")
        entry = {"title": doc["title"]}
        src = doc["_file"]
        for lang, p, suffix in ((langs[0], src, ""), ("en", src.with_name(src.stem + ".en.md"), ".en")):
            if p.is_file() and (lang == langs[0] or "en" in langs):
                _, body = read_doc(p)
                (out / "research" / f"{slug}{suffix}.html").write_text(
                    PAGE.format(lang=lang, title=html.escape(doc["title"]), body=_md(body)), encoding="utf-8")
                entry[lang] = f"research/{slug}{suffix}.html"
        research[did] = entry

    (out / "data").mkdir(parents=True, exist_ok=True)
    public = {k: v for k, v in meta.items() if k != "fdesign"}
    js = (f"/* generated by `fcontext research session build {sid}` — do not edit */\n"
          "window.FRES = window.FRES || {sessions: {}, locales: {}};\n"
          f"FRES.sessions[{json.dumps(sid)}] = "
          + json.dumps({"meta": public, "data": data, "research": research}, ensure_ascii=False) + ";\n")
    for lang in langs[1:]:
        js += (f"FRES.locales[{json.dumps(lang)}] = Object.assign(FRES.locales[{json.dumps(lang)}] || {{}}, "
               + json.dumps(cats[lang], ensure_ascii=False) + ");\n")
    (out / "data" / f"fres-{sid}.js").write_text(js, encoding="utf-8")

    (out / "locale").mkdir(parents=True, exist_ok=True)
    for lang, fname in locales.items():
        lf = out / "locale" / f"{fname}.json"
        cur = json.loads(lf.read_text(encoding="utf-8")) if lf.is_file() else {}
        cur = {k: v for k, v in cur.items() if not k.startswith(sid + ".")}
        cur.update(cats[lang])
        lf.write_text(json.dumps(cur, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"  ✓ {sid} → fdesign {fproj}: {len(cats[langs[0]])} text keys, {len(research)} research pages")
    print(f"    {(out / 'data' / f'fres-{sid}.js').relative_to(root)}")
    for m in missing:
        print(f"  ✗ research document not found: {m}")
    untranslated = [k for k, v in cats[langs[-1]].items() if not v] if len(langs) > 1 else []
    if untranslated:
        print(f"  ! untranslated ({langs[-1]}): {', '.join(untranslated[:8])}")
    return 1 if missing else 0
