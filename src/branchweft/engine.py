"""Read committed Git trees and a bounded slice of first-parent history.

Net changes are a tree-to-tree diff. An event is a commit's diff against its
first parent, including merges. A path can have a history-only row without
being reverted: it merely isn't in the net diff (e.g. a temporary file).
A detected rename is one destination event; earlier source events follow it
only when a unique, non-reused source/destination pair can be verified.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time


class AnalysisError(Exception):
    """An error suitable for display to the user."""


_SHA = re.compile(rb"[0-9a-f]{40}|[0-9a-f]{64}")
_LIMIT = 8 * 1024 * 1024
_RENAME_LIMIT = 200
_STATUS = {
    b"A": "added", b"D": "deleted", b"M": "modified", b"R": "renamed",
    b"C": "copied", b"T": "type-changed", b"U": "unmerged",
}
_DIFF_FLAGS = [
    "--no-ext-diff", "--no-textconv", "--no-color", "--no-relative", "--find-renames",
    f"-l{_RENAME_LIMIT}", "--ignore-submodules=none",
]


def _decode(data):
    # Surrogate escapes preserve distinct paths even on non-Unicode filesystems.
    # JSON output must escape them (json.dumps' default behavior).
    return data.decode("utf-8", "surrogateescape")


class _Git:
    def __init__(self, repo, timeout):
        self.repo = os.fspath(repo)
        self.deadline = time.monotonic() + timeout
        self.git = shutil.which("git")
        if not self.git:
            raise AnalysisError("Git is required but was not found on PATH.")
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                        GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1",
                        GIT_PAGER="cat", LC_ALL="C")
        # An explicit repo argument should not inherit another repository's
        # index, worktree or object store from a caller's shell.
        for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                    "GIT_NAMESPACE", "GIT_PREFIX"):
            self.env.pop(key, None)

    def check(self):
        if time.monotonic() >= self.deadline:
            raise AnalysisError("Git analysis timed out. Try a smaller history window or a longer timeout.")

    def run(self, *args, optional=False):
        self.check()
        try:
            p = subprocess.Popen(
                [self.git, "-C", self.repo, "--no-pager", "-c", "core.fsmonitor=false",
                 "-c", "maintenance.auto=false", "-c", "diff.renames=true", *args],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=self.env,
            )
        except OSError as exc:
            raise AnalysisError(f"Could not start Git: {exc}") from exc
        out, err = bytearray(), bytearray()
        overflow = threading.Event()

        def drain(pipe, buffer, cap):
            with pipe:
                while chunk := pipe.read1(64 * 1024):
                    available = cap - len(buffer)
                    buffer.extend(chunk[:available])
                    if len(chunk) > available:
                        overflow.set()
                        try:
                            p.kill()
                        except OSError:
                            pass
                        return

        readers = [threading.Thread(target=drain, args=(pipe, data, cap), daemon=True)
                   for pipe, data, cap in ((p.stdout, out, _LIMIT), (p.stderr, err, 128 * 1024))]
        for worker in readers:
            worker.start()
        try:
            p.wait(timeout=max(self.deadline - time.monotonic(), 0))
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            self.check()
            raise AnalysisError("Git analysis timed out.")
        for worker in readers:
            worker.join(max(self.deadline - time.monotonic(), 0))
        self.check()
        if overflow.is_set():
            raise AnalysisError("Git output exceeded the analysis limit. Try a smaller comparison.")
        if p.returncode:
            if optional:
                return None
            message = bytes(err).decode("utf-8", "replace").strip().splitlines()
            raise AnalysisError(message[0] if message else f"Git failed ({args[0]}).")
        return bytes(out)

    def resolve(self, ref):
        result = self.run("rev-parse", "--verify", "--end-of-options", ref + "^{commit}", optional=True)
        return result.decode("ascii").strip() if result else None


def _fields(data):
    fields = data.split(b"\0")
    if fields[-1] != b"":
        raise AnalysisError("Git returned an incomplete diff.")
    return fields[:-1]


def _change(code, tokens, index):
    if index >= len(tokens):
        raise AnalysisError("Git returned a change with no path.")
    index += 1
    if code[:1] in (b"R", b"C"):
        if index >= len(tokens):
            raise AnalysisError("Git returned an incomplete rename.")
        return (code[:1], tokens[index - 1], tokens[index]), index + 1
    return (code[:1], None, tokens[index - 1]), index


def _net(data):
    tokens = _fields(data)
    changes = {}
    i = 0
    while i < len(tokens) and tokens[i].startswith(b":"):
        code = tokens[i].rsplit(b" ", 1)[-1]
        (code, old, path), i = _change(code, tokens, i + 1)
        changes[path] = {"path": _decode(path), "old_path": _decode(old) if old is not None else None,
                         "status": _STATUS.get(code, "changed"), "added": None, "deleted": None,
                         "net": True}
    while i < len(tokens):
        try:
            added, deleted, path = tokens[i].split(b"\t", 2)
            i += 1
            if not path:
                _, path = tokens[i:i + 2]
                i += 2
            if path in changes:
                changes[path]["added"] = None if added == b"-" else int(added)
                changes[path]["deleted"] = None if deleted == b"-" else int(deleted)
        except ValueError as exc:
            raise AnalysisError("Git returned an invalid line-count record.") from exc
    return changes


def _history(data):
    tokens = _fields(data)
    events = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if not token:
            continue
        if _SHA.fullmatch(token):
            if i + 1 >= len(tokens):
                raise AnalysisError("Git returned an incomplete commit.")
            parents = tokens[i].split()
            subject = tokens[i + 1].decode("utf-8", "replace")
            events.append((token.decode("ascii"), parents, subject, []))
            i += 2
        elif events:
            change, i = _change(token.lstrip(b"\n"), tokens, i)
            events[-1][3].append(change)
        else:
            raise AnalysisError("Git returned history without commit metadata.")
    return events


def _rename_pairs(net, events):
    candidates = {row["old_path"].encode("utf-8", "surrogateescape"): path for path, row in net.items()
                  if row["status"] == "renamed"}
    # Build an index once; checking each rename against every event would turn
    # large comparisons into a quadratic scan.
    relevant = set(candidates) | set(candidates.values())
    records = {path: [] for path in relevant}
    for number, (_, _, _, changes) in enumerate(events):
        for change in changes:
            _, old, path = change
            if old in records:
                records[old].append((number, change))
            if path in records:
                records[path].append((number, change))
    verified = {}
    for old, new in candidates.items():
        expected = (b"R", old, new)
        direct = [n for n, change in records[old] if change == expected]
        if len(direct) != 1:
            continue
        crossing = direct[0]
        if (all(change == expected or (n < crossing and change[0] in (b"M", b"T"))
                for n, change in records[old])
                and all(change == expected or (n > crossing and change[0] in (b"M", b"T"))
                        for n, change in records[new])):
            verified[old] = new
    return verified


def _result(repo, base, head, net, events, warnings, complete):
    renames = _rename_pairs(net, events) if complete else {}
    rows = dict(net)
    commits = []
    touched = set()
    net_names = set(net)
    # A source in the net diff is already represented by its rename row, even
    # if lineage is too ambiguous to attach all source touches to that row.
    rename_sources = {row["old_path"].encode("utf-8", "surrogateescape") for row in net.values()
                      if row["status"] == "renamed"}
    ambiguous = False
    for sha, _, subject, changes in events:
        paths = set()
        for _, _, path in changes:
            path = renames.get(path, path)
            paths.add(path)
            touched.add(path)
        commits.append({"sha": sha, "subject": subject, "files": [_decode(path) for path in sorted(paths)]})
        for path in paths:
            if path not in rows:
                if not complete:
                    continue
                if path in rename_sources:
                    ambiguous = True
                    continue
                rows[path] = {"path": _decode(path), "old_path": None, "status": "history-only",
                              "added": None, "deleted": None, "net": False}
            rows[path].setdefault("commits", []).append(sha)
    if ambiguous:
        warnings.append("Some rename-source touches remain visible only in commit details because path lineage was ambiguous.")
    for row in rows.values():
        row.setdefault("commits", [])
        row["touches"] = len(row["commits"])
    files = [rows[key] for key in sorted(rows, key=lambda key: (key not in net_names, key))]
    return {
        "schema": 1, "repo": repo, "base": base, "head": head, "commits": commits, "files": files,
        "summary": {"net_files": len(net), "touched_files": len(touched),
                    "history_only": len(rows) - len(net), "commits": len(commits),
                    "added": sum(row["added"] or 0 for row in files),
                    "deleted": sum(row["deleted"] or 0 for row in files)},
        "warnings": warnings,
    }


def analyze(repo: str | Path = ".", *, base: str | None = None, head: str = "HEAD",
            max_commits: int = 120, timeout: float = 4.0) -> dict:
    """Analyze committed changes; the local checkout and index are not read.

    An explicit base uses its merge-base with head when available. Without a
    base, prefer the tracked upstream, origin's default, then local main/master.
    If none yields a useful base, compare the latest bounded first-parent window
    or, when the root is visible, the entire available history from an empty tree.
    """
    if not isinstance(max_commits, int) or isinstance(max_commits, bool) or not 1 <= max_commits <= 2000:
        raise AnalysisError("The history window must be between 1 and 2,000 commits.")
    if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        raise AnalysisError("The timeout must be a positive number.")
    if any(not isinstance(ref, str) or not ref or "\0" in ref for ref in (head, base) if ref is not None):
        raise AnalysisError("Git revisions must be non-empty strings.")
    git = _Git(repo, timeout)
    top = git.run("rev-parse", "--show-toplevel", optional=True)
    if top is None:
        if git.run("rev-parse", "--is-bare-repository", optional=True) != b"true\n":
            raise AnalysisError("No Git repository found at the requested path.")
        top = git.run("rev-parse", "--absolute-git-dir")
    name = Path(os.fsdecode(top.removesuffix(b"\n"))).name
    head_sha = git.resolve(head)
    if not head_sha:
        if head == "HEAD" and base is None and git.run("symbolic-ref", "-q", "HEAD", optional=True):
            return _result(name, {"sha": "", "label": "No base"}, {"sha": "", "label": "HEAD"},
                           {}, [], ["This repository has no commits to compare."], False)
        raise AnalysisError(f"Could not resolve head revision {head!r}.")
    shallow = git.run("rev-parse", "--is-shallow-repository") == b"true\n"
    warnings = ["This is a shallow repository; older history may be missing."] if shallow else []
    base_sha = base_label = None
    if base is not None:
        base_sha = git.resolve(base)
        if not base_sha:
            raise AnalysisError(f"Could not resolve base revision {base!r}.")
        base_label = base
        common = git.run("merge-base", base_sha, head_sha, optional=True)
        if common:
            common_sha = common.decode("ascii").strip()
            if common_sha != base_sha:
                base_label = f"merge base of {base}"
                base_sha = common_sha
        else:
            warnings.append("No merge base is visible; showing a tree comparison without history attribution.")
    else:
        # @{upstream} belongs to the checked-out branch, not an arbitrary ref.
        candidates = ([] if head != "HEAD" else ["@{upstream}"]) + [
            "refs/remotes/origin/HEAD", "refs/heads/main", "refs/heads/master"]
        for ref in candidates:
            candidate = git.resolve(ref)
            if not candidate or candidate == head_sha:
                continue
            common = git.run("merge-base", candidate, head_sha, optional=True)
            if common and common.decode("ascii").strip() != head_sha:
                base_sha = common.decode("ascii").strip()
                base_label = f"merge base of {ref}" if base_sha != candidate else ref
                break
    no_common = base is not None and not common
    empty_tree = False
    if base_sha is None:
        older = git.run("rev-list", "--first-parent", f"--max-count={max_commits + 1}", head_sha).splitlines()
        if len(older) > max_commits:
            base_sha = older[-1].decode("ascii")
            base_label = f"{max_commits} first-parent commits back"
            warnings.append("No branch base was found; showing the latest first-parent window.")
        elif shallow:
            base_sha = older[-1].decode("ascii")
            base_label = "oldest visible first-parent commit"
        else:
            base_sha = git.run("hash-object", "-t", "tree", "--stdin").decode("ascii").strip()
            base_label = "empty tree"
            empty_tree = True
    data = git.run("diff", *_DIFF_FLAGS, "--raw", "--numstat", "-z", base_sha, head_sha, "--")
    net = _net(data)
    events, truncated = [], False
    if not no_common and base_sha != head_sha:
        args = [head_sha] if empty_tree else [f"{base_sha}..{head_sha}"]
        history = git.run(
            "log", "--first-parent", "--diff-merges=first-parent", "--root", "--name-status", "-z",
            "--encoding=UTF-8", "--no-notes", "--no-show-signature", "--no-decorate", "--format=%x00%x00%H%x00%P%x00%s%x00",
            f"--max-count={max_commits + 1}", *_DIFF_FLAGS, *args, "--",
        )
        events = _history(history)
        truncated = len(events) > max_commits
        events = list(reversed(events[:max_commits]))
        if shallow and any(not parents for _, parents, _, _ in events):
            events = [event for event in events if event[1]]
            truncated = True
        if truncated:
            warnings.append("History is incomplete; history-only paths and rename lineage are omitted.")
    result = _result(name, {"sha": base_sha, "label": base_label}, {"sha": head_sha, "label": head},
                     net, events, warnings, not (no_common or truncated))
    git.check()
    return result
