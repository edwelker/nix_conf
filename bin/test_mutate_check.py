"""Tests for the mutate-check helper (run as a subprocess, like real use)."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("mutate-check")
SOURCE = b"def f():\n    return 1\n"
PY = sys.executable


def run(*args, cwd=None):
    return subprocess.run(
        [PY, str(SCRIPT), *map(str, args)], capture_output=True, text=True, cwd=cwd, check=False
    )


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout


@pytest.fixture
def target(tmp_path):
    path = tmp_path / "mod.py"
    path.write_bytes(SOURCE)
    return path


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    (root / "mod.py").write_bytes(SOURCE)
    (root / "other.txt").write_text("one\ntwo\n")
    git(root, "add", ".")
    git(root, "commit", "-qm", "init")
    return root


def checker(target, expected):
    """A test command that passes only while the file still has `expected` text."""
    code = f"import sys; sys.exit(0 if {expected!r} in open({str(target)!r}).read() else 1)"
    return ["--", PY, "-c", code]


def test_killed_mutant_exits_0_and_restores(target):
    result = run(target, "--replace", "return 1", "return 2", *checker(target, "return 1"))
    assert result.returncode == 0
    assert "KILLED: test failed under mutation (exit 1)" in result.stdout
    assert target.read_bytes() == SOURCE


def test_survived_mutant_exits_1_and_restores(target):
    result = run(target, "--replace", "return 1", "return 2", "--", PY, "-c", "pass")
    assert result.returncode == 1
    assert "SURVIVED: test passed under mutation" in result.stdout
    assert target.read_bytes() == SOURCE


def test_mutation_is_visible_to_test_command(target):
    result = run(target, "--replace", "return 1", "return 2", *checker(target, "return 2"))
    assert result.returncode == 1


def test_patch_mode_applies_and_restores(target, tmp_path):
    patch = tmp_path / "m.patch"
    patch.write_text("--- mod.py\n+++ mod.py\n@@ -1,2 +1,2 @@\n def f():\n-    return 1\n+    return 9\n")
    result = run(target, "--patch", patch, *checker(target, "return 1"))
    assert result.returncode == 0
    assert target.read_bytes() == SOURCE
    assert sorted(p.name for p in tmp_path.iterdir()) == ["m.patch", "mod.py"]


def test_bad_patch_exits_2_without_modifying(target, tmp_path):
    patch = tmp_path / "bad.patch"
    patch.write_text("--- mod.py\n+++ mod.py\n@@ -1,2 +1,2 @@\n nope\n-zzz\n+yyy\n")
    result = run(target, "--patch", patch, "--", PY, "-c", "pass")
    assert result.returncode == 2
    assert target.read_bytes() == SOURCE


def test_preserves_uncommitted_edits_and_other_dirty_files(repo):
    mod = repo / "mod.py"
    mod.write_bytes(SOURCE + b"# uncommitted feature\n")
    (repo / "other.txt").write_text("one\ntwo\nthree\n")
    before_diff, before_stat = git(repo, "diff"), git(repo, "diff", "--stat")
    assert "uncommitted feature" in before_diff

    result = run(mod, "--replace", "return 1", "return 2", "--", PY, "-c", "raise SystemExit(3)")

    assert result.returncode == 0
    assert git(repo, "diff") == before_diff
    assert git(repo, "diff", "--stat") == before_stat
    assert mod.read_bytes() == SOURCE + b"# uncommitted feature\n"


@pytest.mark.parametrize(
    ("old", "label"),
    [("not present", "0 matches"), ("return", "ambiguous")],
)
def test_missing_or_ambiguous_match_exits_2_untouched(tmp_path, old, label):
    path = tmp_path / "m.py"
    path.write_bytes(b"return 1\nreturn 2\n")
    result = run(path, "--replace", old, "x", "--", PY, "-c", "pass")
    assert result.returncode == 2
    assert path.read_bytes() == b"return 1\nreturn 2\n"
    assert label in result.stderr


def test_overlapping_matches_count_as_ambiguous(tmp_path):
    path = tmp_path / "m.txt"
    path.write_bytes(b"aaa")
    result = run(path, "--replace", "aa", "b", "--", PY, "-c", "pass")
    assert result.returncode == 2
    assert path.read_bytes() == b"aaa"


def test_old_text_may_start_with_dashes(tmp_path):
    path = tmp_path / "m.txt"
    path.write_bytes(b"x = -1\n")
    result = run(path, "--replace", "-1", "--2", "--", PY, "-c", "pass")
    assert result.returncode == 1
    assert path.read_bytes() == b"x = -1\n"


def test_non_utf8_bytes_restored_exactly(tmp_path):
    path = tmp_path / "m.bin"
    raw = b"\xff\xfe keep \x00 me\r\nmutate\n"
    path.write_bytes(raw)
    result = run(path, "--replace", "mutate", "changed", "--", PY, "-c", "pass")
    assert result.returncode == 1
    assert path.read_bytes() == raw


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT])
def test_interrupt_during_test_restores_file(target, tmp_path, sig):
    marker = tmp_path / "started"
    code = f"import pathlib, time; pathlib.Path({str(marker)!r}).touch(); time.sleep(60)"
    proc = subprocess.Popen(
        [PY, str(SCRIPT), str(target), "--replace", "return 1", "return 2", "--", PY, "-c", code],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    deadline = time.time() + 15
    while not marker.exists() and time.time() < deadline:
        time.sleep(0.05)
    assert marker.exists()
    assert target.read_bytes() != SOURCE
    proc.send_signal(sig)
    _, err = proc.communicate(timeout=15)
    assert proc.returncode == 2
    assert "interrupted" in err
    assert target.read_bytes() == SOURCE


def test_test_command_killed_by_signal_counts_as_killed(target):
    code = "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"
    result = run(target, "--replace", "return 1", "return 2", "--", PY, "-c", code)
    assert result.returncode == 0
    assert target.read_bytes() == SOURCE


def test_restore_failure_exits_2(repo):
    mod = repo / "mod.py"
    # The test command dirties another tracked file, so `git diff` no longer matches.
    code = f"open({str(repo / 'other.txt')!r}, 'a').write('x')"
    result = run(mod, "--replace", "return 1", "return 2", "--", PY, "-c", code)
    assert result.returncode == 2
    assert "RESTORE FAILED" in result.stderr
    assert mod.read_bytes() == SOURCE


def test_missing_test_command_exits_2_and_restores(target):
    result = run(target, "--replace", "return 1", "return 2", "--", "/nonexistent/cmd")
    assert result.returncode == 2
    assert target.read_bytes() == SOURCE


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["{t}"],
        ["{t}", "--replace", "a", "--", "true"],
        ["{t}", "--replace", "a", "b"],
        ["{t}", "--replace", "a", "b", "--"],
        ["{t}", "--bogus", "x", "--", "true"],
        ["/nonexistent/file", "--replace", "a", "b", "--", "true"],
    ],
)
def test_usage_errors_exit_2(target, args):
    result = run(*[a.format(t=target) for a in args])
    assert result.returncode == 2
    assert target.read_bytes() == SOURCE


def test_directory_target_rejected(tmp_path):
    assert run(tmp_path, "--replace", "a", "b", "--", "true").returncode == 2


def test_script_is_executable():
    assert os.access(SCRIPT, os.X_OK)
