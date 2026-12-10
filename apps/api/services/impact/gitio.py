"""
Thin, defensive wrapper around the git CLI.

Everything the engine knows about a repository comes through here: trees and
blob contents (read straight from the object database -- no working tree is
ever checked out, so repository code is never written to disk as files, let
alone executed), diffs, and history.

Security posture: refs and paths supplied by users are validated before they
reach argv (no leading '-', so they can never be parsed as options), every
invocation runs with prompts and system config disabled, and every call has a
timeout.
"""
import os
import re
import subprocess
from dataclasses import dataclass, field

_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/\-]{0,199}(?:[~^][0-9]{0,3})*$")
_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")

DEFAULT_TIMEOUT = 120


class GitError(RuntimeError):
    """A git command failed. The message carries git's stderr (never secrets:
    URLs we clone are validated public github.com URLs without credentials)."""


class InvalidRefError(ValueError):
    """A user-supplied ref is syntactically unsafe or does not exist."""


def validate_ref(ref: str) -> str:
    ref = (ref or "").strip()
    if not _REF_RE.match(ref) or ".." in ref or ref.endswith((".lock", "/", ".")) or "//" in ref:
        raise InvalidRefError(f"invalid git ref: {ref!r}")
    return ref


def _git_env() -> dict:
    env = dict(os.environ)
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "true",
            "SSH_ASKPASS": "true",
            "GIT_CONFIG_NOSYSTEM": "1",
            "LC_ALL": "C",
        }
    )
    return env


@dataclass
class ChangedFile:
    path: str
    status: str  # A, M, D, R, C, T
    old_path: str | None = None
    added: int = 0
    deleted: int = 0
    binary: bool = False


@dataclass
class TreeEntry:
    path: str
    blob: str
    size: int


@dataclass
class Commit:
    sha: str
    author_name: str
    author_email: str
    timestamp: int
    subject: str
    files: list = field(default_factory=list)  # list[tuple[path, added, deleted]]


def _unquote(path: str) -> str:
    """git C-quotes paths with unusual bytes when core.quotepath can't avoid it."""
    if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
        body = path[1:-1]
        try:
            return body.encode("latin-1", "backslashreplace").decode("unicode_escape").encode(
                "latin-1"
            ).decode("utf-8", "replace")
        except Exception:
            return body
    return path


class GitRepo:
    def __init__(self, path: str):
        self.path = path

    # -- plumbing ---------------------------------------------------------
    def run(self, *args: str, input_bytes: bytes | None = None, timeout: int = DEFAULT_TIMEOUT) -> bytes:
        cmd = ["git", "-C", self.path, "-c", "core.quotepath=off", "-c", "protocol.file.allow=never", *args]
        try:
            proc = subprocess.run(
                cmd,
                input=input_bytes,
                capture_output=True,
                timeout=timeout,
                env=_git_env(),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise GitError(f"git {args[0]} timed out after {timeout}s") from exc
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", "replace").strip()
            raise GitError(f"git {args[0]} failed: {err[:500]}")
        return proc.stdout

    def text(self, *args: str, timeout: int = DEFAULT_TIMEOUT) -> str:
        return self.run(*args, timeout=timeout).decode("utf-8", "replace")

    # -- refs -------------------------------------------------------------
    def resolve(self, ref: str) -> str:
        """Ref (branch, tag, sha, refs/...) -> full commit sha."""
        if not _SHA_RE.match(ref):
            validate_ref(ref)
        try:
            return self.text("rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}").strip()
        except GitError as exc:
            raise InvalidRefError(f"ref not found: {ref}") from exc

    def merge_base(self, a: str, b: str) -> str:
        try:
            return self.text("merge-base", a, b).strip()
        except GitError:
            # Unrelated histories: fall back to the base itself.
            return a

    def merged_base(self, base: str, head: str) -> str | None:
        """If `head` is already merged into `base`, return the first parent of
        the commit that merged it (the base as it was just before the merge),
        so an already-merged change can still be analysed. None otherwise."""
        try:
            path = self.text("rev-list", "--ancestry-path", "--first-parent", "--reverse", f"{head}..{base}").split()
        except GitError:
            return None
        if not path:
            return None
        try:
            return self.text("rev-parse", "--verify", "--quiet", f"{path[0]}^1").strip() or None
        except GitError:
            return None

    def commit_time(self, sha: str) -> int:
        return int(self.text("show", "-s", "--format=%ct", sha).strip() or 0)

    # -- trees & blobs ----------------------------------------------------
    def ls_tree(self, sha: str) -> dict:
        """path -> TreeEntry for every blob in the commit's tree (recursive)."""
        out = self.run("ls-tree", "-r", "-l", "-z", sha)
        entries: dict = {}
        for record in out.split(b"\0"):
            if not record:
                continue
            meta, _, raw_path = record.partition(b"\t")
            parts = meta.split()
            if len(parts) != 4 or parts[1] != b"blob":
                continue  # submodules (commit) and anything unexpected
            size = int(parts[3]) if parts[3].isdigit() else 0
            path = raw_path.decode("utf-8", "replace")
            entries[path] = TreeEntry(path=path, blob=parts[2].decode(), size=size)
        return entries

    def read_blobs(self, blob_shas: list) -> dict:
        """blob sha -> bytes, read in a single `git cat-file --batch` call."""
        unique = list(dict.fromkeys(blob_shas))
        if not unique:
            return {}
        out = self.run("cat-file", "--batch", input_bytes=("\n".join(unique) + "\n").encode(), timeout=300)
        blobs: dict = {}
        pos = 0
        n = len(out)
        while pos < n:
            nl = out.index(b"\n", pos)
            header = out[pos:nl].split()
            pos = nl + 1
            if len(header) < 3 or header[1] == b"missing":
                continue
            size = int(header[2])
            blobs[header[0].decode()] = out[pos : pos + size]
            pos += size + 1  # content + trailing newline
        return blobs

    # -- diffs ------------------------------------------------------------
    def diff(self, base: str, head: str) -> list:
        """Files changed between two commits, with rename detection and line counts."""
        status_out = self.run("diff", "--name-status", "-z", "-M", base, head).split(b"\0")
        changes: dict = {}
        order: list = []
        i = 0
        while i < len(status_out):
            code = status_out[i].decode()
            if not code:
                i += 1
                continue
            letter = code[0]
            if letter in ("R", "C"):
                old, new = status_out[i + 1].decode("utf-8", "replace"), status_out[i + 2].decode("utf-8", "replace")
                changes[new] = ChangedFile(path=new, status=letter, old_path=old)
                order.append(new)
                i += 3
            else:
                path = status_out[i + 1].decode("utf-8", "replace")
                changes[path] = ChangedFile(path=path, status=letter)
                order.append(path)
                i += 2

        num_out = self.run("diff", "--numstat", "-z", "-M", base, head).split(b"\0")
        i = 0
        while i < len(num_out):
            rec = num_out[i].decode("utf-8", "replace")
            if not rec:
                i += 1
                continue
            parts = rec.split("\t")
            if len(parts) < 3:
                i += 1
                continue
            added, deleted, path = parts[0], parts[1], parts[2]
            if path == "":  # rename: old and new follow as separate records
                path = num_out[i + 2].decode("utf-8", "replace")
                i += 3
            else:
                i += 1
            cf = changes.get(path)
            if cf is None:
                continue
            if added == "-":
                cf.binary = True
            else:
                cf.added, cf.deleted = int(added), int(deleted)
        return [changes[p] for p in order]

    # -- history ----------------------------------------------------------
    def log(self, rev: str, max_commits: int = 2000, *, exclude: str | None = None) -> list:
        """Non-merge commits reachable from `rev` (optionally excluding `exclude`),
        newest first, with per-file line counts."""
        args = [
            "log",
            "--no-merges",
            "--no-renames",
            "--numstat",
            f"--max-count={max_commits}",
            "--format=%x1e%H%x1f%an%x1f%ae%x1f%at%x1f%s",
            rev,
        ]
        if exclude:
            args.append(f"^{exclude}")
        args.append("--")
        out = self.text(*args, timeout=300)
        commits: list = []
        for chunk in out.split("\x1e"):
            if not chunk.strip():
                continue
            header, _, body = chunk.partition("\n")
            fields = header.split("\x1f")
            if len(fields) < 5:
                continue
            commit = Commit(
                sha=fields[0],
                author_name=fields[1],
                author_email=fields[2].lower(),
                timestamp=int(fields[3] or 0),
                subject=fields[4][:200],
            )
            for line in body.splitlines():
                parts = line.split("\t")
                if len(parts) != 3:
                    continue
                a, d, p = parts
                commit.files.append(
                    (_unquote(p), int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0)
                )
            commits.append(commit)
        return commits
