"""Tests for fcontext.sessions — sessions built into fdesign projects."""
import builtins
import json
from pathlib import Path

import pytest

from fcontext import research as R
from fcontext import sessions as S


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def ready(workspace: Path) -> Path:
    write(R.research_dir(workspace) / "proj" / "research" / "T1.md", "# T1\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
    write(R.research_dir(workspace) / "proj" / "research" / "T1.en.md", "# T1 en\n")
    (workspace / ".fdesign" / "projects" / "site").mkdir(parents=True)
    assert S.session_new(workspace, "s1", title="Session one", fdesign="site", projects=["proj"]) == 0
    d = S.sessions_dir(workspace) / "s1"
    meta, body = R.read_doc(d / "session.md")
    meta["research"] = ["proj/research/T1", "proj/research/ghost"]
    (d / "session.md").write_text(R.dump_frontmatter(meta, body), encoding="utf-8")
    write(d / "data" / "c1.json", json.dumps({
        "title": {"zh": "标题", "en": "Title"},
        "items": [{"id": "x", "t": {"zh": "甲", "en": ""}}, {"t": {"zh": "乙", "en": "B"}}],
        "n": 3,
    }))
    return workspace


class TestNewList:
    def test_new_and_list(self, ready, capsys):
        assert S.session_list(ready) == 0
        out = capsys.readouterr().out
        assert "s1" in out and "fdesign: site" in out and "projects: proj" in out and "data: 1" in out

    def test_new_errors_and_hint(self, workspace, capsys):
        assert S.session_new(workspace, "s2", projects=["ghost"]) == 1
        assert S.session_new(workspace, "s2") == 0
        assert "set fdesign.project" in capsys.readouterr().out
        assert S.session_new(workspace, "s2") == 1
        assert (S.sessions_dir(workspace) / "s2" / "outline.md").exists()

    def test_list_empty(self, workspace, capsys):
        assert S.session_list(workspace) == 0
        assert "no sessions" in capsys.readouterr().out
        S.sessions_dir(workspace).mkdir(parents=True)
        assert S.session_list(workspace) == 0


class TestConf:
    def test_fdesign_conf_variants(self):
        assert S._fdesign_conf({}) == ("", S.DEFAULT_LOCALES)
        assert S._fdesign_conf({"fdesign": "site"}) == ("site", S.DEFAULT_LOCALES)
        assert S._fdesign_conf({"fdesign": {"project": "p", "locales": "en, de:de_DE"}}) == ("p", {"en": "en", "de": "de_DE"})


class TestBuild:
    def test_build(self, ready, capsys):
        out_dir = ready / ".fdesign" / "projects" / "site" / "build"
        write(out_dir / "locale" / "en.json", json.dumps({"s1.old": "x", "other": "keep"}))
        assert S.session_build(ready, "s1") == 1  # one research id is missing
        out = capsys.readouterr().out
        assert "research document not found: proj/research/ghost" in out
        assert "untranslated (en): s1.c1.items.x.t" in out
        js = (out_dir / "data" / "fres-s1.js").read_text()
        assert 'FRES.sessions["s1"]' in js and '"k": "s1.c1.title"' in js and '"s1.c1.items.1.t"' in js
        assert 'FRES.locales["en"]' in js and '"fdesign"' not in js
        en = json.loads((out_dir / "locale" / "en.json").read_text())
        assert en["other"] == "keep" and "s1.old" not in en and en["s1.c1.title"] == "Title"
        assert (out_dir / "locale" / "zh_CN.json").exists()
        assert (out_dir / "research" / "proj--research--T1.html").exists()
        assert (out_dir / "research" / "proj--research--T1.en.html").exists()

    def test_build_single_locale_without_markdown(self, ready, capsys, monkeypatch):
        d = S.sessions_dir(ready) / "s1"
        meta, body = R.read_doc(d / "session.md")
        meta["research"] = ["proj/research/T1"]
        meta["fdesign"] = {"project": "site", "locales": "zh:zh_CN"}
        (d / "session.md").write_text(R.dump_frontmatter(meta, body), encoding="utf-8")
        real_import = builtins.__import__

        def no_markdown(name, *a, **k):
            if name == "markdown":
                raise ImportError
            return real_import(name, *a, **k)

        monkeypatch.setattr(builtins, "__import__", no_markdown)
        assert S.session_build(ready, "s1") == 0
        out_dir = ready / ".fdesign" / "projects" / "site" / "build"
        assert "<pre>" in (out_dir / "research" / "proj--research--T1.html").read_text()
        assert not (out_dir / "research" / "proj--research--T1.en.html").exists()
        assert "untranslated" not in capsys.readouterr().out

    def test_markdown_renderer_used_when_available(self, monkeypatch):
        import sys
        import types
        fake = types.ModuleType("markdown")
        fake.markdown = lambda text, extensions=None: "<p>rendered</p>"
        monkeypatch.setitem(sys.modules, "markdown", fake)
        assert S._md("x") == "<p>rendered</p>"

    def test_build_errors(self, workspace, capsys):
        assert S.session_build(workspace, "nope") == 1
        S.session_new(workspace, "s3")
        assert S.session_build(workspace, "s3") == 1
        d = S.sessions_dir(workspace) / "s3"
        meta, body = R.read_doc(d / "session.md")
        meta["fdesign"] = {"project": "ghost"}
        (d / "session.md").write_text(R.dump_frontmatter(meta, body), encoding="utf-8")
        assert S.session_build(workspace, "s3") == 1
        err = capsys.readouterr().err
        assert "no session" in err and "set fdesign.project" in err and "'ghost' not found" in err
