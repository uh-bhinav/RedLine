"""
Knowledge distribution: who knows the code being changed, and does the
author?

bus factor (per file) -- the smallest number of people who together made
    >= 75% of the file's commits. 1 means one person holds the knowledge.
familiarity -- share of changed lines (in files that already existed) that
    fall in files the change's authors have committed to before.
suggested reviewers -- the strongest historical owners of the changed
    lines, excluding the authors themselves.

Identities are matched by email, displayed by name; emails never appear in
the report.
"""
from collections import Counter

BUS_FACTOR_COVERAGE = 0.75


def bus_factor(authors: Counter) -> int:
    total = sum(authors.values())
    if total == 0:
        return 0
    covered, k = 0, 0
    for _, n in authors.most_common():
        covered += n
        k += 1
        if covered >= BUS_FACTOR_COVERAGE * total:
            break
    return k


def analyze(history, changed_files: list, authors: dict) -> dict:
    """authors: email -> display name of the people who made the change."""
    author_emails = set(authors)
    per_file: dict = {}
    reviewer_weight: Counter = Counter()
    reviewer_files: Counter = Counter()
    familiar_lines = 0
    existing_lines = 0

    for cf in changed_files:
        lookup = cf.old_path or cf.path
        fh = history.files.get(lookup)
        lines = max(cf.added + cf.deleted, 1)
        if fh is None or fh.commits == 0:
            per_file[cf.path] = {"owners": [], "bus_factor": 0, "author_familiar": None, "new_file": True}
            continue
        total = sum(fh.authors.values())
        owners = [
            {"name": history.names.get(email, "unknown"), "commits": n, "share": round(n / total, 3)}
            for email, n in fh.authors.most_common(3)
        ]
        familiar = any(e in fh.authors for e in author_emails)
        per_file[cf.path] = {
            "owners": owners,
            "bus_factor": bus_factor(fh.authors),
            "author_familiar": familiar if author_emails else None,
            "new_file": False,
        }
        existing_lines += lines
        if familiar:
            familiar_lines += lines
        for email, n in fh.authors.items():
            if email in author_emails:
                continue
            reviewer_weight[email] += lines * (n / total)
            reviewer_files[email] += 1

    reviewers = [
        {"name": history.names.get(email, "unknown"), "files": reviewer_files[email], "weight": round(w, 1)}
        for email, w in reviewer_weight.most_common(3)
    ]
    familiarity = (familiar_lines / existing_lines) if existing_lines and author_emails else None
    return {
        "per_file": per_file,
        "suggested_reviewers": reviewers,
        "familiarity": round(familiarity, 3) if familiarity is not None else None,
        "authors": sorted(set(authors.values())),
    }
