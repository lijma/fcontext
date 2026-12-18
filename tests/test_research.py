"""Tests for fcontext.research — library, citations, index, search, import, check."""
import json
from pathlib import Path

import pytest

from fcontext import research as R


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def lib(workspace: Path) -> Path:
    base = R.research_dir(workspace)
    write(base / "alpha" / "README.md",
          "---\nid: alpha\ntitle: Alpha study\nmethod: evidence-benchmarking\nstatus: framing\n"
          "question: How do agents work?\nrefs:\n  - beta\n---\n\n# Alpha study\n\nAbout agents.\n")
    write(base / "alpha" / "research" / "notes.md",
          "# Notes\n\nSee [[beta/research/core#Intro]] and [[missing/doc]] and [[topic/t1]].\n"
          "Also [loop](../../beta/research/core.md) and [guide](https://example.com/guide).\n"
          "Raw https://example.com/raw. and `[[in/code]]`\n\n```\n[[in/fence]]\n```\n")
    write(base / "beta" / "research" / "core.md",
          "---\ntitle: Core ideas\nsummary: The core of it\n---\n\n## Intro\nAgent loop basics https://example.com/guide\n")
    write(base / "beta" / "research" / "same.md", "# Same\n")
    write(base / "gamma" / "research" / "same.md", "# Same too\n")
    write(base / "_sessions" / "s1" / "outline.md", "# Outline\n\nUses [[alpha]].\n")
    write(workspace / ".fcontext" / "_topics" / "t1.md", "# Topic one\n\nAgent topic, see [[alpha/research/notes]].\n")
    return workspace


class TestFrontmatter:
    def test_round_trip(self):
        meta = {"id": "x", "tags": [], "refs": ["a", "b"], "fd": {"project": "p", "locales": "zh:zh_CN"},
                "q": "a: b", "empty": "", "dash": "-x"}
        text = R.dump_frontmatter(meta, "\n\nbody\n")
        back, body = R.parse_frontmatter(text)
        assert back == meta
        assert body == "body\n"

    def test_inline_and_quoted(self):
        meta, _ = R.parse_frontmatter(
            "---\n# comment\n\na: [x, 'y', ]\nb: \"q\"\nm:\n  k: v\nl:\n- one\n- two\n---\nbody")
        assert meta == {"a": ["x", "y"], "b": "q", "m": {"k": "v"}, "l": ["one", "two"]}

    def test_mixed_nested_becomes_list_then_map(self):
        meta, _ = R.parse_frontmatter("---\nk: v\n  - item\n  sub: x\n---\n")
        assert meta == {"k": {"sub": "x"}}

    def test_no_frontmatter(self):
        assert R.parse_frontmatter("# hi") == ({}, "# hi")
        assert R.parse_frontmatter("---\nunterminated") == ({}, "---\nunterminated")

    def test_stray_lines_ignored(self):
        meta, _ = R.parse_frontmatter("---\n  orphan: x\n- orphan\nnot a pair\n---\n")
        assert meta == {}

    def test_top_level_list_after_scalar_key(self):
        meta, _ = R.parse_frontmatter("---\nk: v\n- a\n---\n")
        assert meta == {"k": ["a"]}


class TestBuild:
    def test_projects_empty_when_no_library(self, workspace):
        assert R.projects(workspace) == []
        ix = R.build(workspace)
        assert ix["docs"] == {}

    def test_citations_backlinks_sources(self, lib):
        ix = R.build(lib)
        docs = ix["docs"]
        notes = docs["alpha/research/notes"]
        assert "beta/research/core" in notes["out"]
        assert "topic/t1" in notes["out"]
        assert notes["broken"] == ["missing/doc"]
        assert "https://example.com/raw" in notes["urls"]
        assert "alpha/research/notes" in docs["beta/research/core"]["backlinks"]
        assert docs["alpha"]["out"] == ["beta"] or "beta" not in docs  # beta has no README
        assert "beta" in docs["alpha"]["broken"]
        assert docs["session/s1/outline"]["out"] == ["alpha"]
        assert docs["topic/t1"]["out"] == ["alpha/research/notes"]
        assert ix["sources"]["https://example.com/guide"]["label"] == "guide"
        assert docs["beta/research/core"]["title"] == "Core ideas"
        assert docs["beta/research/core"]["summary"] == "The core of it"

    def test_refs_scalar_and_ambiguous(self, lib):
        write(R.research_dir(lib) / "delta" / "README.md", "---\nrefs: alpha\n---\n\n[[same]] [[notes.md]]\n")
        docs = R.build(lib)["docs"]
        assert docs["delta"]["out"] == ["alpha", "alpha/research/notes"]
        assert docs["delta"]["broken"] == ["same"]

    def test_title_and_summary_fallbacks(self, workspace):
        base = R.research_dir(workspace)
        write(base / "p" / "research" / "plain.md",
              "```\ncode\n```\n![img](x.png)\n| t |\n**Bold [link](u) text** " + "x" * 200 + "\n")
        write(base / "p" / "research" / "empty.md", "# Only heading\n")
        write(base / "p" / "node_modules" / "skip.md", "# skipped\n")
        docs = R.build(workspace)["docs"]
        assert docs["p/research/plain"]["title"] == "plain"
        assert docs["p/research/plain"]["summary"].startswith("Bold link text")
        assert docs["p/research/plain"]["summary"].endswith("…")
        assert docs["p/research/empty"]["summary"] == ""
        assert "p/node_modules/skip" not in docs

    def test_dedupe_cited_by(self, workspace):
        write(R.research_dir(workspace) / "p" / "research" / "a.md", "[x](https://e.com) [y](https://e.com)\n")
        assert R.build(workspace)["sources"]["https://e.com"]["cited_by"] == ["p/research/a"]


class TestIndex:
    def test_write_index(self, lib, capsys):
        st = R.reindex(lib)
        assert st["broken"] == 2
        out = R.research_dir(lib) / "_index"
        cat = (out / "catalog.md").read_text()
        assert "[[alpha]] Alpha study | evidence-benchmarking | framing | How do agents work?" in cat
        assert "## Sessions" in cat and "## Topics" in cat
        assert "[guide](https://example.com/guide)" in (out / "sources.md").read_text()
        graph = json.loads((out / "graph.json").read_text())
        assert "_text" not in graph["docs"]["alpha"]
        assert "2 broken" in capsys.readouterr().out

    def test_many_citers_truncated(self, workspace):
        for i in range(8):
            write(R.research_dir(workspace) / "p" / "research" / f"d{i}.md", "https://e.com/x\n")
        R.reindex(workspace)
        assert "…" in (R.research_dir(workspace) / "_index" / "sources.md").read_text()

    def test_no_broken_suffix(self, workspace, capsys):
        write(R.research_dir(workspace) / "p" / "README.md", "# P\n")
        R.reindex(workspace)
        assert "broken" not in capsys.readouterr().out

    def test_lib_index_reports_broken(self, lib, capsys):
        assert R.lib_index(lib) == 0
        assert "broken citation [[missing/doc]]" in capsys.readouterr().out


class TestSearchShow:
    def test_search_ranks_and_prints(self, lib, capsys):
        assert R.lib_search(lib, ["agent"]) == 0
        out = capsys.readouterr().out
        assert "alpha" in out and ":" in out

    def test_search_title_or_id_only(self, lib):
        ix = R.build(lib)
        assert R.search(ix, "same")
        assert R.search(ix, "zzz-not-there") == []

    def test_search_no_match(self, lib, capsys):
        assert R.lib_search(lib, ["qqqqq"]) == 1
        assert "no match" in capsys.readouterr().out

    def test_show_project(self, lib, capsys):
        assert R.lib_show(lib, "[[alpha]]") == 0
        out = capsys.readouterr().out
        assert "method: evidence-benchmarking" in out
        assert "cites → beta/research/core, topic/t1" in out
        assert "cited by ← session/s1/outline, topic/t1" in out

    def test_show_project_without_readme(self, lib, capsys):
        assert R.lib_show(lib, "gamma") == 0
        assert "cites → —" in capsys.readouterr().out

    def test_show_doc(self, lib, capsys):
        assert R.lib_show(lib, "notes") == 0
        out = capsys.readouterr().out
        assert "broken: missing/doc" in out and "external sources: 2" in out

    def test_show_doc_clean(self, lib, capsys):
        assert R.lib_show(lib, "beta/research/core") == 0
        out = capsys.readouterr().out
        assert "broken" not in out and "cites → —" in out

    def test_show_ambiguous_and_missing(self, lib, capsys):
        assert R.lib_show(lib, "same") == 1
        assert R.lib_show(lib, "nothing") == 1
        err = capsys.readouterr().err
        assert "matches 2" in err and "matches 0" in err


class TestImport:
    def test_import_moves(self, workspace, capsys):
        src = write(workspace / "references" / "My Notes" / "a.md", "# A\n").parent
        write(src / ".DS_Store", "x")
        write(src / "img" / "p.png", "x")
        assert R.lib_import(workspace, str(src), pid="ref-notes") == 0
        dest = R.research_dir(workspace) / "ref-notes"
        assert not src.exists()
        assert (dest / "research" / "a.md").exists()
        assert not (dest / "research" / ".DS_Store").exists()
        meta, body = R.read_doc(dest / "README.md")
        assert meta["kind"] == "reference" and meta["imported_from"] == "references/My Notes"
        assert meta["title"] == "My Notes"
        assert "[[ref-notes/research/<doc>]]" in body

    def test_import_default_id_outside_root_keeps_existing_meta(self, workspace, tmp_path_factory):
        outside = tmp_path_factory.mktemp("outside") / "Some Dir"
        write(outside / "x.md", "x")
        write(R.research_dir(workspace) / "some-dir" / "README.md", "---\ntitle: Kept\ncreated: 2020-01-01\n---\n")
        assert R.lib_import(workspace, str(outside), index=False) == 0
        meta, _ = R.read_doc(R.research_dir(workspace) / "some-dir" / "README.md")
        assert meta["title"] == "Kept" and meta["created"] == "2020-01-01"
        assert meta["imported_from"] == str(outside)

    def test_import_errors(self, workspace, capsys):
        assert R.lib_import(workspace, str(workspace / "nope")) == 1
        inside = R.research_dir(workspace) / "x"
        inside.mkdir(parents=True)
        assert R.lib_import(workspace, str(inside)) == 1
        assert R.lib_import(workspace, str(R.research_dir(workspace))) == 1
        src = write(workspace / "d" / "a.md", "x").parent
        (R.research_dir(workspace) / "d" / "research").mkdir(parents=True)
        assert R.lib_import(workspace, str(src)) == 1
        err = capsys.readouterr().err
        assert "not a directory" in err and "already inside" in err and "already exists" in err

    def test_slug(self):
        assert R._slug("How To Build!") == "how-to-build"
        assert R._slug("中文 目录") == "中文-目录"
        assert R._slug("!!!") == "ref"


class TestCheck:
    def test_method_checks_and_alignment(self, workspace, capsys):
        base = R.research_dir(workspace) / "p"
        write(base / "README.md", "---\nmethod: evidence-benchmarking\n---\n\n# P\n")
        write(base / "research" / "part3" / "T1.md",
              "# T1\n\n## 场景\n这有差距\n> 引用里的差距可以\n不用\"差距\"\n| ① | x | ◐ | ✓ ok |\n"
              "## 判定依据（逐格）\n- PATH 2.0：◐ 没证据\n- PATH 3.0：◐ 有 `a.ts:12`\n")
        write(base / "research" / "part3" / "T1.en.md", "# T1\n\n## Scene\nthere is a gap\n")
        write(base / "research" / "part4" / "T2.md",
              "| R1 | a | b | c | 第一步 | M | 双方 | 否 |\n| R2 | a | b | c | 明年 | M | x | 否 |\n")
        write(base / "research" / "BRIEF.md", "差距")
        assert R.check(workspace) == 1
        out = capsys.readouterr().out
        assert "T1.md:4: wording — avoid '差距'" in out
        assert "T1.md:5" not in out and "T1.md:6" not in out
        assert "◐/○ verdict has no reason" in out
        assert "T1.md:9: ◐/○ verdict without evidence" in out
        assert "T1.md:10" not in out
        assert "missing heading '## 推荐做法（一句话）'" in out
        assert "T1.en.md:4: wording — avoid 'gap'" in out
        assert "T1.en.md: 4 lines vs 10 in T1.md" in out
        assert "table rows" in out and "headings vs" in out
        assert "T2.md:2: direction row" in out and "T2.md:1:" not in out
        assert "BRIEF" not in out

    def test_scope_and_clean(self, lib, capsys):
        assert R.check(lib, [str(R.research_dir(lib) / "beta")]) == 0
        assert "✓ 2 files, 0 issues" in capsys.readouterr().out

    def test_broken_and_no_method(self, lib, capsys):
        assert R.check(lib) == 1
        out = capsys.readouterr().out
        assert "broken citation [[missing/doc]]" in out

    def test_unknown_method_is_ignored(self, workspace, capsys):
        write(R.research_dir(workspace) / "p" / "README.md", "---\nmethod: nope\n---\n\n差距\n")
        assert R.check(workspace) == 0

    def test_en_without_source(self, workspace):
        write(R.research_dir(workspace) / "p" / "research" / "x.en.md", "fine\n")
        assert R.check(workspace) == 0
