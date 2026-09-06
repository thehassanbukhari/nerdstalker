from collections import defaultdict


def total_language_bytes(repos, languages_by_repo):
    """Sum byte counts per language across all repos. Returns {language: total_bytes}."""
    totals = defaultdict(int)
    for repo in repos:
        langs = languages_by_repo.get(repo["id"], {})
        for lang, byte_count in langs.items():
            totals[lang] += byte_count
    return dict(totals)


def commits_per_month(repos, commits_by_repo):
    """Count commits grouped by YYYY-MM across all repos. Returns {month: count}, sorted by month."""
    counts = defaultdict(int)
    for repo in repos:
        dates = commits_by_repo.get(repo["id"], [])
        for date in dates:
            month = date[:7]  # "2026-09-03" -> "2026-09"
            counts[month] += 1
    return dict(sorted(counts.items()))


def commits_per_day(repos, commits_by_repo):
    """Count commits grouped by exact date (YYYY-MM-DD) across all repos. Returns {date: count}."""
    counts = defaultdict(int)
    for repo in repos:
        dates = commits_by_repo.get(repo["id"], [])
        for date in dates:
            counts[date] += 1
    return dict(counts)


def top_repos_by_stars(repos, n=5):
    """Returns the top n repos sorted by stars descending."""
    return sorted(repos, key=lambda r: r["stars"], reverse=True)[:n]


def top_n_languages(lang_totals, n=8):
    """Collapses everything past the top n into an 'Other' bucket."""
    sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)
    top = sorted_langs[:n]
    rest = sorted_langs[n:]

    result = dict(top)
    if rest:
        result["Other"] = sum(bytes_count for _, bytes_count in rest)
    return result


def recent_months_only(monthly_commits, months=12):
    """Keep only the most recent N months from a {month: count} dict."""
    sorted_months = sorted(monthly_commits.items())
    return dict(sorted_months[-months:])


def commits_per_repo(repos, commits_by_repo, n=10):
    """Returns top n repos by commit count. [{"name": str, "commits": int}, ...]"""
    counts = []
    for repo in repos:
        commit_count = len(commits_by_repo.get(repo["id"], []))
        counts.append({"name": repo["name"], "commits": commit_count})
    return sorted(counts, key=lambda x: x["commits"], reverse=True)[:n]
