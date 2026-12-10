import urllib.error

import pytest

from apps.api.services.impact import repo_source
from apps.api.services.impact.gitio import GitRepo, InvalidRefError, validate_ref
from apps.api.services.impact.repo_source import RepoSourceError, parse_github_url, resolve_pull_request

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("url,slug", [
    ("https://github.com/pallets/flask", "pallets/flask"),
    ("https://github.com/pallets/flask/", "pallets/flask"),
    ("https://github.com/pallets/flask.git", "pallets/flask"),
    ("  https://github.com/uh-bhinav/RedLine ", "uh-bhinav/RedLine"),
])
def test_valid_github_urls(url, slug):
    assert parse_github_url(url).slug == slug


@pytest.mark.parametrize("url", [
    "git@github.com:pallets/flask.git",
    "http://github.com/pallets/flask",
    "https://gitlab.com/a/b",
    "https://github.com.evil.com/a/b",
    "https://user:token@github.com/a/b",
    "https://github.com/a/b/tree/main",
    "https://github.com/a/..",
    "https://github.com/a/.hidden",
    "file:///etc/passwd",
    "https://github.com/-bad/repo",
    "",
])
def test_rejected_urls(url):
    with pytest.raises(RepoSourceError):
        parse_github_url(url)


@pytest.mark.parametrize("ref", ["main", "feature/x-y", "v1.2.3", "HEAD~2", "abc123^1", "refs/redline/pr/7/head"])
def test_valid_refs(ref):
    assert validate_ref(ref) == ref


@pytest.mark.parametrize("ref", ["--upload-pack=x", "-x", "a..b", "a b", "a;rm", "x.lock", "a//b", "", "a/"])
def test_invalid_refs(ref):
    with pytest.raises(InvalidRefError):
        validate_ref(ref)


class _FakeCache:
    def __init__(self, head=True, merge=False):
        self.flags = (head, merge)

    def fetch_pr(self, git, n):
        return self.flags


def _pr_repo(repo):
    repo.commit({"a.py": "x = 1\n"}, "init")
    base = repo.commit({"a.py": "x = 2\n"}, "base")
    repo.branch("pr")
    head = repo.commit({"a.py": "x = 3\n"}, "pr work")
    repo.ref("refs/redline/pr/7/head", head)
    repo.checkout("main")
    return base, head


def test_resolve_pr_uses_api_metadata(repo, monkeypatch):
    _pr_repo(repo)
    monkeypatch.setattr(repo_source, "github_pr_metadata", lambda *a, **k: {
        "title": "Make x three", "user": {"login": "octo"}, "base": {"ref": "main"}, "head": {"ref": "pr"},
        "html_url": "https://github.com/o/r/pull/7",
    })
    rc = resolve_pull_request(_FakeCache(), GitRepo(repo.path), parse_github_url("https://github.com/o/r"), 7)
    assert (rc.base_ref, rc.head_ref, rc.title, rc.author) == ("main", "refs/redline/pr/7/head", "Make x three", "octo")


def test_resolve_pr_falls_back_to_default_branch_without_api(repo, monkeypatch):
    _pr_repo(repo)
    monkeypatch.setattr(repo_source, "github_pr_metadata", lambda *a, **k: None)
    rc = resolve_pull_request(_FakeCache(), GitRepo(repo.path), parse_github_url("https://github.com/o/r"), 7)
    assert rc.head_ref == "refs/redline/pr/7/head" and rc.base_ref in ("HEAD", "main") and rc.title is None


def test_resolve_pr_missing_raises(repo, monkeypatch):
    _pr_repo(repo)
    monkeypatch.setattr(repo_source, "github_pr_metadata", lambda *a, **k: None)
    with pytest.raises(RepoSourceError):
        resolve_pull_request(_FakeCache(head=False), GitRepo(repo.path), parse_github_url("https://github.com/o/r"), 9)


def test_metadata_network_failure_returns_none(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(repo_source.urllib.request, "urlopen", boom)
    assert repo_source.github_pr_metadata(parse_github_url("https://github.com/o/r"), 1) is None


def test_metadata_404_is_user_error(monkeypatch):
    def notfound(*a, **k):
        raise urllib.error.HTTPError("u", 404, "nf", {}, None)
    monkeypatch.setattr(repo_source.urllib.request, "urlopen", notfound)
    with pytest.raises(RepoSourceError):
        repo_source.github_pr_metadata(parse_github_url("https://github.com/o/r"), 1)
