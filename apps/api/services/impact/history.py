"""
Commit-history mining: per-file churn and authorship, plus the co-change
matrix that powers "you probably forgot to change X".

Only history *before* the change is mined (up to the merge base), so the
analysis reflects what the team knew when the change was proposed.

Bulk commits (more than `max_cochange_files` files -- formatting sweeps,
renames, vendoring) are excluded from co-change statistics: they couple
everything to everything and would drown out real signal. This is the
standard filter in the logical-coupling literature (e.g. Zimmermann et al.,
"Mining Version Histories to Guide Software Changes").
"""
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

DAY = 86400


@dataclass
class FileHistory:
    commits: int = 0
    eligible_commits: int = 0  # commits counted for co-change (non-bulk)
    added: int = 0
    deleted: int = 0
    recent_commits: int = 0
    authors: Counter = field(default_factory=Counter)  # email -> commits
    first_ts: int = 0
    last_ts: int = 0


@dataclass
class History:
    commits_considered: int = 0
    eligible_commits: int = 0
    files: dict = field(default_factory=dict)  # path -> FileHistory
    neighbors: dict = field(default_factory=dict)  # path -> {path: co-change count}
    examples: dict = field(default_factory=dict)  # (a, b) sorted -> [(sha, subject)] newest first
    names: dict = field(default_factory=dict)  # email -> most recent display name
    window_start: int = 0
    window_end: int = 0

    def file(self, path: str) -> FileHistory:
        return self.files.get(path) or FileHistory()


def mine(commits: list, *, max_cochange_files: int = 30, recent_days: int = 90, now_ts: int | None = None) -> History:
    """commits: gitio.Commit list, newest first."""
    h = History(commits_considered=len(commits))
    if not commits:
        return h
    h.window_end = commits[0].timestamp
    h.window_start = commits[-1].timestamp
    reference = now_ts if now_ts is not None else h.window_end
    recent_cutoff = reference - recent_days * DAY

    for c in commits:
        h.names.setdefault(c.author_email, c.author_name)
        paths = sorted({p for p, _, _ in c.files})
        for p, a, d in c.files:
            fh = h.files.get(p)
            if fh is None:
                fh = h.files[p] = FileHistory(first_ts=c.timestamp, last_ts=c.timestamp)
            fh.added += a
            fh.deleted += d
        for p in paths:
            fh = h.files[p]
            fh.commits += 1
            fh.authors[c.author_email] += 1
            fh.first_ts = min(fh.first_ts, c.timestamp)
            fh.last_ts = max(fh.last_ts, c.timestamp)
            if c.timestamp >= recent_cutoff:
                fh.recent_commits += 1
        if not paths or len(paths) > max_cochange_files:
            continue
        h.eligible_commits += 1
        for p in paths:
            h.files[p].eligible_commits += 1
        for a, b in combinations(paths, 2):
            h.neighbors.setdefault(a, {})
            h.neighbors.setdefault(b, {})
            h.neighbors[a][b] = h.neighbors[a].get(b, 0) + 1
            h.neighbors[b][a] = h.neighbors[b].get(a, 0) + 1
            ex = h.examples.setdefault((a, b), [])
            if len(ex) < 3:
                ex.append((c.sha, c.subject))
    return h
