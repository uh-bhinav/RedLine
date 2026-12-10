"""
Fixtures for the Blast Radius test suite: real, throwaway git repositories
built commit by commit, so the engine is exercised against genuine git
behaviour (trees, renames, merge bases, history) rather than mocks.
"""
import os
import subprocess

import pytest


class RepoBuilder:
    def __init__(self, path):
        self.path = str(path)
        self._clock = 1_700_000_000
        os.makedirs(self.path, exist_ok=True)
        self._git("init", "-q", "-b", "main")

    def _git(self, *args, author=("Alice", "alice@example.com")):
        env = dict(os.environ)
        stamp = f"{self._clock} +0000"
        env.update(
            GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=stamp,
            GIT_COMMITTER_NAME=author[0], GIT_COMMITTER_EMAIL=author[1], GIT_COMMITTER_DATE=stamp,
            GIT_CONFIG_NOSYSTEM="1", HOME=self.path,
        )
        out = subprocess.run(["git", "-C", self.path, *args], capture_output=True, env=env, check=True)
        return out.stdout.decode().strip()

    def write(self, files: dict):
        for rel, content in files.items():
            full = os.path.join(self.path, rel)
            if content is None:
                if os.path.exists(full):
                    os.remove(full)
                continue
            os.makedirs(os.path.dirname(full) or self.path, exist_ok=True)
            with open(full, "w") as fh:
                fh.write(content)

    def commit(self, files: dict, message: str = "change", author=("Alice", "alice@example.com")) -> str:
        self._clock += 3600
        self.write(files)
        self._git("add", "-A")
        self._git("commit", "-q", "--allow-empty", "-m", message, author=author)
        return self._git("rev-parse", "HEAD")

    def mv(self, src: str, dst: str):
        self._git("mv", src, dst)

    def branch(self, name: str, start: str = "HEAD"):
        self._git("checkout", "-q", "-b", name, start)

    def checkout(self, name: str):
        self._git("checkout", "-q", name)

    def merge(self, branch: str, message: str = "merge") -> str:
        self._clock += 3600
        self._git("merge", "--no-ff", "-q", "-m", message, branch)
        return self._git("rev-parse", "HEAD")

    def ref(self, name: str, sha: str):
        self._git("update-ref", name, sha)


@pytest.fixture
def repo(tmp_path):
    return RepoBuilder(tmp_path / "repo")
