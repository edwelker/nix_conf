"""Tests for the inbox-drop helper (run as a subprocess, like real use)."""

import datetime
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("inbox-drop")
TODAY = datetime.date.today().isoformat()


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout


def run(root, *args, stdin=""):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True,
        text=True,
        input=stdin,
        check=False,
    )


@pytest.fixture
def root(tmp_path):
    (tmp_path / "verification" / "inbox").mkdir(parents=True)
    (tmp_path / "other" / "inbox").mkdir(parents=True)
    (tmp_path / "notachief").mkdir()
    return tmp_path


@pytest.fixture
def repo(root):
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    (root / "verification" / "inbox" / ".gitkeep").write_text("")
    (root / "scratch.txt").write_text("base\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def test_drop_writes_header_and_commits_only_that_file(repo):
    (repo / "scratch.txt").write_text("dirty\n")
    (repo / "untracked.txt").write_text("x\n")
    (repo / "other" / "inbox" / "staged.md").write_text("Topic: staged\n")
    git(repo, "add", "other/inbox/staged.md")

    result = run(
        repo,
        "verification",
        "--topic",
        "Fix the Thing!",
        "--from",
        "me",
        "--body",
        "hello",
    )

    assert result.returncode == 0, result.stderr
    path = Path(result.stdout.strip())
    assert path == repo / "verification" / "inbox" / f"{TODAY}-fix-the-thing.md"
    assert path.read_text() == (
        "Source: agent\nKind: fix\nSize: S\nFrom: me\nTopic: Fix the Thing!\n\nhello\n"
    )
    rel = f"verification/inbox/{path.name}"
    assert git(repo, "show", "--name-only", "--format=%s", "HEAD").split() == [
        "verification:",
        "drop",
        "fix-the-thing",
        rel,
    ]
    status = git(repo, "status", "--porcelain")
    assert " M scratch.txt" in status
    assert "?? untracked.txt" in status
    assert "A  other/inbox/staged.md" in status
    assert rel not in status


def test_from_omitted_when_empty_and_no_commit(repo):
    result = run(
        repo,
        "verification",
        "--topic",
        "t",
        "--body",
        "b",
        "--no-commit",
        "--source",
        "eddie",
        "--kind",
        "fyi",
        "--size",
        "L",
    )

    text = Path(result.stdout.strip()).read_text()
    assert text == "Source: eddie\nKind: fyi\nSize: L\nTopic: t\n\nb\n"
    assert "?? verification/inbox/" in git(repo, "status", "--porcelain")
    assert git(repo, "log", "--format=%s").strip() == "init"


def test_collision_never_overwrites(root):
    first = run(root, "verification", "--topic", "same", "--body", "one")
    second = run(root, "verification", "--topic", "same", "--body", "two")
    third = run(root, "verification", "--topic", "same", "--body", "three")

    paths = [Path(r.stdout.strip()) for r in (first, second, third)]
    assert [p.name for p in paths] == [
        f"{TODAY}-same.md",
        f"{TODAY}-same-2.md",
        f"{TODAY}-same-3.md",
    ]
    assert [p.read_text().splitlines()[-1] for p in paths] == ["one", "two", "three"]


@pytest.mark.parametrize("chief", ["../etc", "..", "a/b", "nope", "notachief", ""])
def test_invalid_chief_exits_2(root, chief):
    result = run(root, chief, "--topic", "t", "--body", "b")

    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    if chief != "":
        assert "other, verification" in result.stderr
    assert not list(root.glob("**/*.md"))


def test_body_from_stdin(root):
    result = run(
        root,
        "verification",
        "--topic",
        "piped",
        "--body",
        "-",
        "--no-commit",
        stdin="line1\nline2\n",
    )

    assert result.returncode == 0
    assert (
        Path(result.stdout.strip())
        .read_text()
        .endswith("Topic: piped\n\nline1\nline2\n")
    )


def test_slug_is_ascii_and_capped(root):
    result = run(root, "verification", "--topic", "Café " + "x" * 80, "--body", "b")
    slug = (
        Path(result.stdout.strip()).name.removeprefix(f"{TODAY}-").removesuffix(".md")
    )
    assert slug == "cafe-" + "x" * 45

    result = run(root, "verification", "--topic", "日本語", "--body", "b")
    assert Path(result.stdout.strip()).name == f"{TODAY}-item.md"


def test_list_sorts_by_source_kind_size_then_name(root):
    inbox = root / "verification" / "inbox"
    items = {
        "z-missing.md": "Topic: no header\n",
        "a-script-fix.md": "Source: script\nKind: fix\nSize: S\nTopic: script fix\n",
        "b-agent-fyi-s.md": "Source: agent\nKind: fyi\nSize: S\nTopic: agent fyi\n",
        "c-chief-fyi.md": "Source: chief\nKind: fyi\nSize: L\nTopic: chief fyi\n",
        "d-eddie-l.md": "Source: eddie\nKind: fix\nSize: L\nTopic: eddie L\n",
        "e-eddie-s.md": "Source: eddie\nKind: fix\nSize: S\nTopic: eddie S\n",
        "f-eddie-dec.md": "Source: eddie\nKind: decision\nSize: S\nTopic: eddie decision\n",
        "g-eddie-m.md": "Source: eddie\nKind: fix\nSize: M\nTopic: eddie M\n",
        "h-agent-fix.md": "Source: agent\nKind: fix\nSize: S\nTopic: agent fix\n",
    }
    for name, text in items.items():
        (inbox / name).write_text(text + "\nbody Source: eddie\n")
    (inbox / "ignored.txt").write_text("Source: eddie\n")

    result = run(root, "--list", "verification")

    assert result.returncode == 0
    lines = result.stdout.splitlines()
    assert lines[0] == "9 waiting"
    order = [line.split()[-1] for line in lines[2:]]
    assert order == [
        "e-eddie-s.md",
        "g-eddie-m.md",
        "d-eddie-l.md",
        "f-eddie-dec.md",
        "c-chief-fyi.md",
        "a-script-fix.md",
        "h-agent-fix.md",
        "b-agent-fyi-s.md",
        "z-missing.md",
    ]
    assert "Chief" not in lines[1]


def test_list_all_chiefs_shows_chief_column(root):
    (root / "verification" / "inbox" / "a.md").write_text("Source: agent\nTopic: v\n")
    (root / "other" / "inbox" / "b.md").write_text("Source: eddie\nTopic: o\n")

    result = run(root, "--list")

    lines = result.stdout.splitlines()
    assert lines[0] == "2 waiting"
    assert lines[1].split()[0] == "Chief"
    assert lines[2].split() == ["other", "eddie", "-/-", "o", "b.md"]
    assert lines[3].split()[:2] == ["verification", "agent"]


def test_list_invalid_chief_exits_2(root):
    assert run(root, "--list", "../etc").returncode == 2


def test_outbox_note_written_and_committed_alone(repo):
    (repo / "scratch.txt").write_text("dirty\n")

    result = run(
        repo,
        "verification",
        "--outbox",
        "--to",
        "eddie",
        "--topic",
        "Need More Info",
        "--body",
        "Include the PR URL.",
    )

    assert result.returncode == 0, result.stderr
    path = Path(result.stdout.strip())
    assert path == repo / "verification" / "outbox" / f"{TODAY}-need-more-info.md"
    assert (
        path.read_text()
        == "From: verification\nTo: eddie\nTopic: Need More Info\n\nInclude the PR URL.\n"
    )
    rel = f"verification/outbox/{path.name}"
    assert git(repo, "show", "--name-only", "--format=%s", "HEAD").split() == [
        "verification:",
        "outbox",
        "need-more-info",
        rel,
    ]
    assert " M scratch.txt" in git(repo, "status", "--porcelain")


def test_outbox_to_defaults_to_all(root):
    result = run(
        root, "verification", "--outbox", "--topic", "t", "--body", "b", "--no-commit"
    )

    assert "To: all\n" in Path(result.stdout.strip()).read_text()


def write_note(root, name, to, topic, body):
    outbox = root / "verification" / "outbox"
    outbox.mkdir(exist_ok=True)
    (outbox / name).write_text(
        f"From: verification\nTo: {to}\nTopic: {topic}\n\n{body}\n"
    )


def test_drop_prints_matching_notes_to_stderr_only(root):
    write_note(root, "a.md", "all", "Say which PR", "Line one.\nLine two.")
    write_note(root, "b.md", "Agent", "Agent only", "For agents.")
    write_note(root, "c.md", "ci-bot", "Bot note", "Matches --from.")

    result = run(
        root,
        "verification",
        "--topic",
        "t",
        "--body",
        "b",
        "--from",
        "The CI-Bot job",
        "--no-commit",
    )

    assert result.returncode == 0
    assert Path(result.stdout.strip()).parent == root / "verification" / "inbox"
    assert result.stdout.count("\n") == 1
    assert result.stderr == (
        "Notes from verification for senders (please follow):\n"
        "- Say which PR\n  Line one.\n  Line two.\n"
        "- Agent only\n  For agents.\n"
        "- Bot note\n  Matches --from.\n"
    )


def test_drop_skips_notes_for_other_senders(root):
    write_note(root, "a.md", "eddie", "Eddie only", "Not for you.")

    result = run(
        root,
        "verification",
        "--topic",
        "t",
        "--body",
        "b",
        "--no-commit",
        "--from",
        "someone",
    )

    assert result.returncode == 0
    assert result.stderr == ""


def test_list_shows_outbox_after_table(root):
    write_note(root, "a.md", "all", "Say which PR", "x")
    write_note(root, "b.md", "eddie", "Eddie only", "y")

    result = run(root, "--list")

    lines = result.stdout.splitlines()
    assert lines[0] == "0 waiting"
    assert lines[1:] == [
        "verification outbox: 2 note(s)",
        "  - Say which PR (to all)",
        "  - Eddie only (to eddie)",
    ]
