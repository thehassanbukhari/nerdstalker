"""Core report-generation pipeline. Used by the GUI, no CLI dependency."""
import sys
from . import cache
from . import fetch
from . import aggregate
from . import render
from .config import CACHE_MAX_AGE_HOURS
from .exceptions import NerdStalkerError, OperationCancelled


def _log(msg):
    # Best-effort console echo. Safe under PyInstaller's --noconsole/--windowed
    # builds where sys.stdout can be None and a bare print() would raise.
    if sys.stdout is not None:
        try:
            print(msg)
        except Exception:
            pass


def fetch_and_store(username, progress_callback=None, cancel_event=None):
    def notify(msg):
        _log(msg)
        if progress_callback:
            progress_callback(msg)

    notify(f"Fetching profile for {username}...")
    user = fetch.get_user(username)
    canonical_username = user["username"]

    notify("Fetching repository list...")
    repos = fetch.get_repos(canonical_username)

    # Collect everything in memory first. The cache is only touched after every
    # request has succeeded, so a cancel, network error or rate limit never
    # leaves a half fetched profile marked as fresh.
    collected = []
    total = len(repos)
    for i, repo in enumerate(repos, start=1):
        if cancel_event and cancel_event.is_set():
            notify("Cancelled.")
            raise OperationCancelled("Fetch cancelled by user.")

        notify(f"Fetching {repo['name']} ({i}/{total})...")
        languages = fetch.get_languages(canonical_username, repo["name"])
        commit_dates = fetch.get_commit_dates(canonical_username, repo["name"])
        collected.append((repo, languages, commit_dates))

    notify("Saving to cache...")
    cache.replace_user_data(user, collected)
    return user, repos


def run_report(username, force, progress_callback=None, cancel_event=None):
    def notify(msg):
        if progress_callback:
            progress_callback(msg)

    if force or cache.is_stale(username, CACHE_MAX_AGE_HOURS):
        user, repos = fetch_and_store(username, progress_callback=progress_callback, cancel_event=cancel_event)
        remaining = fetch.get_rate_limit_remaining()
        rate_status = f"{remaining} API requests left this hour" if remaining else "Fetched live"
    else:
        notify(f"Loading cached data for {username}...")
        _log(f"Using cached data for {username} (less than {CACHE_MAX_AGE_HOURS}h old).")
        user = cache.get_cached_user(username)
        repos = cache.get_cached_repos(username)
        rate_status = "Loaded from cache, no API requests used"

    notify("Structuring data...")
    languages_by_repo = cache.get_languages_by_repo(repos)
    commits_by_repo = cache.get_commits_by_repo(repos)
    lang_totals = aggregate.total_language_bytes(repos, languages_by_repo)
    monthly_commits = aggregate.commits_per_month(repos, commits_by_repo)
    daily_commits = aggregate.commits_per_day(repos, commits_by_repo)
    top_repos = aggregate.top_repos_by_stars(repos, n=5)
    top_commit_repos = aggregate.commits_per_repo(repos, commits_by_repo, n=10)
    chart_langs = aggregate.top_n_languages(lang_totals, n=8)
    chart_commits = aggregate.recent_months_only(monthly_commits, months=12)

    notify("Building visualization...")
    output_path = render.render_report(user, repos, chart_langs, chart_commits, top_repos, top_commit_repos, rate_status, daily_commits)
    _log(f"Report saved: {output_path}")
    return output_path
