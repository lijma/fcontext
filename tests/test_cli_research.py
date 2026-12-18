"""CLI wiring for `fcontext research lib|method|session`."""
from pathlib import Path

from fcontext.cli import main


def run(ws: Path, *args: str) -> int:
    return main(["research", "--dir", str(ws), *args])


def test_not_a_workspace(empty_dir, capsys):
    assert run(empty_dir, "lib", "index") == 1
    assert "not an fcontext workspace" in capsys.readouterr().err


def test_help_levels(workspace, capsys):
    assert run(workspace) == 0
    assert run(workspace, "lib") == 0
    assert run(workspace, "method") == 0
    assert run(workspace, "session") == 0
    out = capsys.readouterr().out
    assert "{lib,method,session}" in out and "promote" in out


def test_full_flow(workspace, capsys):
    src = workspace / "references" / "notes"
    src.mkdir(parents=True)
    (src / "a.md").write_text("# Agents\n\nagent loop\n")
    assert run(workspace, "lib", "import", str(src), "--id", "ref-notes", "--title", "Notes") == 0
    assert run(workspace, "method", "list") == 0
    assert run(workspace, "method", "show", "evidence-benchmarking") == 0
    assert run(workspace, "method", "new", "mine", "--extends", "evidence-benchmarking", "--name", "Mine",
               "--summary", "s") == 0
    assert run(workspace, "method", "promote", "mine") == 0
    assert run(workspace, "method", "promote", "mine", "--force") == 0
    assert run(workspace, "method", "new", "u", "--user") == 0
    assert run(workspace, "method", "start", "mine", "proj", "--title", "Proj") == 0
    assert run(workspace, "lib", "index") == 0
    assert run(workspace, "lib", "search", "agent", "--limit", "3") == 0
    assert run(workspace, "lib", "show", "ref-notes") == 0
    assert run(workspace, "lib", "check") == 0
    assert run(workspace, "lib", "check", str(workspace / ".fcontext" / "_research" / "proj")) == 0
    assert run(workspace, "session", "new", "s1", "--projects", "proj, ref-notes", "--fdesign", "site",
               "--title", "S") == 0
    assert run(workspace, "session", "list") == 0
    assert run(workspace, "session", "build", "s1") == 1  # fdesign project does not exist
    (workspace / ".fdesign" / "projects" / "site").mkdir(parents=True)
    assert run(workspace, "session", "build", "s1") == 0
    out = capsys.readouterr().out
    assert "ref-notes" in out and "Evidence Benchmarking" in out
