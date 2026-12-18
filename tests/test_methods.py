"""Tests for fcontext.methods — layered, extensible research method packs."""
from __future__ import annotations
import json
from pathlib import Path

import pytest

from fcontext import methods as M
from fcontext import research as R


def pack(base: Path, mid: str, meta: str = "", checks: dict | None = None, templates: dict | None = None) -> Path:
    d = base / mid
    (d / "templates").mkdir(parents=True, exist_ok=True)
    (d / "METHOD.md").write_text(f"---\nid: {mid}\n{meta}---\n\n# {mid}\n\nBody of {mid}.\n", encoding="utf-8")
    if checks is not None:
        (d / "checks.json").write_text(json.dumps(checks), encoding="utf-8")
    for rel, text in (templates or {}).items():
        (d / "templates" / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / "templates" / rel).write_text(text, encoding="utf-8")
    return d


def ws_methods(root: Path) -> Path:
    return R.research_dir(root) / "_methods"


def user_methods() -> Path:
    return M.user_home() / "_research" / "_methods"


class TestBuiltin:
    def test_evidence_benchmarking_ships(self, workspace):
        m = M.load_method(workspace, "evidence-benchmarking")
        assert m["layer"] == "built-in"
        assert m["name"] == "Evidence Benchmarking"
        assert "when" in m["meta"] and m["meta"]["maturity"] == "tried"
        assert set(m["templates"]) == {"scenarios.md", "glossary.md", "part3/BRIEF.md", "part4/BRIEF.md"}
        assert m["checks"]["banned_words"]["en"]

    def test_user_home_default(self, monkeypatch):
        monkeypatch.delenv("FCONTEXT_HOME")
        assert M.user_home() == Path.home() / ".fcontext"

    def test_missing(self, workspace):
        assert M.load_method(workspace, "nope") is None


class TestLayers:
    def test_precedence_workspace_user_experience(self, workspace):
        exp = workspace / ".fcontext" / "_experiences" / "team" / "_research" / "_methods"
        pack(exp, "shared", "name: From experience\n")
        (workspace / ".fcontext" / "_experiences" / "file.txt").write_text("x")
        assert M.load_method(workspace, "shared")["layer"] == "experience"
        pack(user_methods(), "shared", "name: From user\n")
        assert M.load_method(workspace, "shared")["layer"] == "user"
        pack(ws_methods(workspace), "shared", "name: From workspace\n")
        m = M.load_method(workspace, "shared")
        assert m["layer"] == "workspace" and m["name"] == "From workspace"

    def test_extends_same_id_and_merge(self, workspace):
        pack(ws_methods(workspace), "evidence-benchmarking", "extends: evidence-benchmarking\n",
             checks={"banned_words": {"en": ["bad"], "de": ["schlecht"]}, "lines": [{"when": "x", "message": "m"}]},
             templates={"scenarios.md": "local", "extra.md": "more"})
        m = M.load_method(workspace, "evidence-benchmarking")
        assert m["layer"] == "workspace" and m["parent"]["layer"] == "built-in"
        assert "bad" in m["checks"]["banned_words"]["en"] and "gap" in m["checks"]["banned_words"]["en"]
        assert m["checks"]["banned_words"]["de"] == ["schlecht"]
        assert len(m["checks"]["lines"]) == 4
        assert m["templates"]["scenarios.md"].read_text() == "local"
        assert "part3/BRIEF.md" in m["templates"] and "extra.md" in m["templates"]

    def test_extends_missing_parent_warns(self, workspace, capsys):
        pack(ws_methods(workspace), "lonely", "extends: ghost\n")
        m = M.load_method(workspace, "lonely")
        assert m["parent"] is None and m["checks"] == {}
        assert "extends 'ghost'" in capsys.readouterr().err

    def test_extends_cycle_stops(self, workspace, capsys):
        pack(ws_methods(workspace), "a", "extends: b\n")
        pack(ws_methods(workspace), "b", "extends: a\n")
        assert M.load_method(workspace, "a") is not None

    def test_all_methods_dedupes(self, workspace):
        pack(ws_methods(workspace), "evidence-benchmarking")
        (ws_methods(workspace) / "not-a-pack").mkdir()
        ids = [m["id"] for m in M.all_methods(workspace)]
        assert ids.count("evidence-benchmarking") == 1


class TestCommands:
    def test_list(self, workspace, capsys):
        pack(ws_methods(workspace), "plain")
        pack(ws_methods(workspace), "scalar", "extends: plain\nwhen: always\n")
        assert M.method_list(workspace) == 0
        out = capsys.readouterr().out
        assert "evidence-benchmarking" in out and "use when:" in out and "not for:" in out
        assert "extends plain" in out and "use when: always" in out

    def test_list_empty(self, workspace, capsys, monkeypatch):
        monkeypatch.setattr(M, "BUILTIN_DIR", workspace / "none")
        assert M.method_list(workspace) == 0
        assert "(no methods)" in capsys.readouterr().out

    def test_show(self, workspace, capsys):
        pack(ws_methods(workspace), "child", "extends: evidence-benchmarking\n")
        assert M.method_show(workspace, "child") == 0
        out = capsys.readouterr().out
        assert "child (workspace" in out and "←  evidence-benchmarking (built-in" in out
        pack(ws_methods(workspace), "bare")
        (ws_methods(workspace) / "bare" / "templates").rmdir()
        assert M.method_show(workspace, "bare") == 0
        assert "templates: —" in capsys.readouterr().out
        assert M.method_show(workspace, "nope") == 1

    def test_new_and_promote(self, workspace, capsys):
        assert M.method_new(workspace, "mine", extends="evidence-benchmarking", name="Mine", summary="s") == 0
        meta, body = R.read_doc(ws_methods(workspace) / "mine" / "METHOD.md")
        assert meta["extends"] == "evidence-benchmarking" and meta["maturity"] == "draft"
        assert "## Pitfalls" in body
        assert M.method_new(workspace, "mine") == 1
        assert M.method_new(workspace, "x", extends="ghost") == 1
        assert M.method_new(workspace, "u", user=True) == 0
        assert (user_methods() / "u" / "METHOD.md").exists()
        assert M.method_promote(workspace, "mine") == 0
        assert M.load_method(workspace, "mine")["layer"] == "workspace"
        assert (user_methods() / "mine" / "METHOD.md").exists()
        assert M.method_promote(workspace, "mine") == 1
        assert M.method_promote(workspace, "mine", force=True) == 0
        assert M.method_promote(workspace, "ghost") == 1

    def test_start(self, workspace, capsys):
        assert M.method_start(workspace, "evidence-benchmarking", "proj", title="Proj") == 0
        d = R.research_dir(workspace) / "proj"
        meta, body = R.read_doc(d / "README.md")
        assert meta["method"] == "evidence-benchmarking" and meta["title"] == "Proj"
        assert "## Framing" in body
        assert "(proj)" in (d / "research" / "part3" / "BRIEF.md").read_text()
        assert (R.research_dir(workspace) / "_index" / "catalog.md").exists()
        assert M.method_start(workspace, "evidence-benchmarking", "proj") == 1
        assert M.method_start(workspace, "ghost", "other") == 1
