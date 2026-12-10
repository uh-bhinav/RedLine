"""
Where repositories come from: public GitHub URLs, mirrored into a local cache.

Only `https://github.com/<owner>/<repo>` is accepted -- no other hosts, no
ssh/file/git protocols, no embedded credentials -- which rules out SSRF and
local-file reads via crafted clone URLs. Mirrors are bare (no working tree)
and refreshed with `git fetch`; a per-repository file lock serialises
concurrent workers on the same mirror.

PR resolution, in order of preference:
  1. GitHub REST API  -> title, author, base branch, head sha
  2. refs/pull/N/merge -> base = first parent, head = second parent
  3. refs/pull/N/head  -> base = the repository's default branch
so analysis still works when the unauthenticated API rate limit (60/h) is hit.
"""
import fcntl
import json
import os
import re
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass

from apps.api.services.impact.gitio import GitError, GitRepo, InvalidRefError, validate_ref

_GITHUB_RE = re.compile(r"^https://github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/([A-Za-z0-9._-]{1,100})/?$")
CLONE_TIMEOUT = 600
API_TIMEOUT = 10


class RepoSourceError(ValueError):
    """User-facing problem with the requested repository or change."""


@dataclass(frozen=True)
class GitHubRepo:
    owner: str
    name: str

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"

    @property
    def slug(self) -> str:
        return f"{self.owner}/{self.name}"


def parse_github_url(url: str) -> GitHubRepo:
    raw = (url or "").strip()
    if raw.endswith(".git"):
        raw = raw[:-4]
    m = _GITHUB_RE.match(raw)
    if not m or m.group(2) in (".", "..") or m.group(2).startswith("."):
        raise RepoSourceError("Repository must be a public GitHub URL like https://github.com/owner/repo")
    return GitHubRepo(m.group(1), m.group(2))


@dataclass
class ResolvedChange:
    base_ref: str
    head_ref: str
    title: str | None = None
    author: str | None = None
    url: str | None = None
    base_label: str | None = None
    head_label: str | None = None


class MirrorCache:
    def __init__(self, root: str):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def path_for(self, repo: GitHubRepo) -> str:
        return os.path.join(self.root, f"{repo.owner.lower()}__{repo.name.lower()}.git")

    @contextmanager
    def locked(self, repo: GitHubRepo):
        lock_path = self.path_for(repo) + ".lock"
        with open(lock_path, "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def sync(self, repo: GitHubRepo) -> GitRepo:
        """Clone on first use, fetch afterwards. Caller holds `locked(repo)`."""
        path = self.path_for(repo)
        if not os.path.isdir(os.path.join(path, "objects")):
            parent = GitRepo(self.root)
            try:
                parent.run("clone", "--bare", "--no-tags", "--quiet", "--", repo.url, path, timeout=CLONE_TIMEOUT)
            except GitError as exc:
                raise RepoSourceError(f"Could not clone {repo.slug}: is it a public repository? ({exc})") from exc
        git = GitRepo(path)
        git.run("fetch", "--quiet", "--prune", "--no-tags", "--force", "origin",
                "+refs/heads/*:refs/heads/*", timeout=CLONE_TIMEOUT)
        return git

    def fetch_pr(self, git: GitRepo, pr_number: int) -> tuple:
        """-> (has_head, has_merge). Fetches refs/pull/N/{head,merge} into refs/redline/pr/N/."""
        has = []
        for kind in ("head", "merge"):
            try:
                git.run("fetch", "--quiet", "--no-tags", "--force", "origin",
                        f"+refs/pull/{pr_number}/{kind}:refs/redline/pr/{pr_number}/{kind}", timeout=CLONE_TIMEOUT)
                has.append(True)
            except GitError:
                has.append(False)
        return has[0], has[1]


def default_branch(git: GitRepo) -> str:
    for candidate in ("HEAD", "main", "master"):
        try:
            git.resolve(candidate)
            return candidate
        except InvalidRefError:
            continue
    raise RepoSourceError("Repository has no default branch")


def github_pr_metadata(repo: GitHubRepo, pr_number: int, token: str = "") -> dict | None:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo.owner}/{repo.name}/pulls/{pr_number}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "redline-blast-radius"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=API_TIMEOUT) as resp:  # noqa: S310 -- fixed https host
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RepoSourceError(f"Pull request #{pr_number} not found in {repo.slug}") from exc
        return None  # rate limited / API down -> fall back to git refs
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


_SHA40 = re.compile(r"^[0-9a-f]{40}$")


def _pr_base_commit(git: GitRepo, sha: str) -> str | None:
    """The PR's base commit as GitHub recorded it (stable after merge, unlike
    the base branch). Fetched by sha if the mirror doesn't have it."""
    if not _SHA40.match(sha):
        return None
    try:
        return git.resolve(sha)
    except InvalidRefError:
        pass
    try:
        git.run("fetch", "--quiet", "--no-tags", "origin", sha, timeout=CLONE_TIMEOUT)
        return git.resolve(sha)
    except (GitError, InvalidRefError):
        return None


def resolve_pull_request(cache: MirrorCache, git: GitRepo, repo: GitHubRepo, pr_number: int, token: str = "") -> ResolvedChange:
    meta = github_pr_metadata(repo, pr_number, token)
    has_head, has_merge = cache.fetch_pr(git, pr_number)
    if not has_head:
        raise RepoSourceError(f"Pull request #{pr_number} not found in {repo.slug}")
    head_ref = f"refs/redline/pr/{pr_number}/head"
    if meta:
        base_branch = meta.get("base", {}).get("ref") or ""
        base_ref = _pr_base_commit(git, meta.get("base", {}).get("sha") or "")
        if base_ref is None:
            try:
                validate_ref(base_branch)
                git.resolve(base_branch)
                base_ref = base_branch
            except (InvalidRefError, ValueError):
                base_ref = default_branch(git)
        return ResolvedChange(
            base_ref=base_ref,
            head_ref=head_ref,
            title=(meta.get("title") or "")[:300] or None,
            author=(meta.get("user") or {}).get("login"),
            url=meta.get("html_url"),
            base_label=base_branch or base_ref,
            head_label=(meta.get("head") or {}).get("ref"),
        )
    if has_merge:
        return ResolvedChange(base_ref=f"refs/redline/pr/{pr_number}/merge^1", head_ref=head_ref,
                              url=f"{repo.url}/pull/{pr_number}", base_label="merge base")
    base = default_branch(git)
    return ResolvedChange(base_ref=base, head_ref=head_ref, url=f"{repo.url}/pull/{pr_number}", base_label=base)
