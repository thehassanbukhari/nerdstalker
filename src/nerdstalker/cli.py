import argparse
import sys
from datetime import datetime
from . import cache
from . import fetch
from . import aggregate
from . import render
from .config import CACHE_MAX_AGE_HOURS
from .exceptions import NerdStalkerError, OperationCancelled


def fetch_and_store(username, progress_callback=None, cancel_event=None):
    def notify(msg):
        print(msg)
        if progress_callback:
            progress_callback(msg)

    notify(f"Fetching profile for {username}...")
    user = fetch.get_user(username)
    canonical_username = user["username"]

    cache.upsert_user(**user)
    cache.clear_user_data(canonical_username)

    notify("Fetching repository list...")
    repos = fetch.get_repos(canonical_username)

    total = len(repos)
    for i, repo in enumerate(repos, start=1):
        if cancel_event and cancel_event.is_set():
            notify("Cancelled.")
            raise OperationCancelled("Fetch cancelled by user.")

        notify(f"Fetching {repo['name']} ({i}/{total})...")
        cache.insert_repo(repo["id"], canonical_username, repo["name"], repo["stars"])
        languages = fetch.get_languages(canonical_username, repo["name"])
        if languages:
            cache.insert_languages(repo["id"], languages)
        commit_dates = fetch.get_commit_dates(canonical_username, repo["name"])
        if commit_dates:
            cache.insert_commits(repo["id"], commit_dates)
    return user, repos


def print_summary(user, repos, rate_status, lang_totals, monthly_commits, top_repos):
    print()
    print(f"{user['name']} (@{user['username']})")
    print(f"Joined GitHub: {user['joined_at'][:10]}")
    print(f"Public repos: {user['public_repos']}")
    print(f"Repos analyzed (excluding forks): {len(repos)}")
    print(f"Data source: {rate_status}")

    if top_repos:
        print()
        print("Top repos by stars:")
        for repo in top_repos[:3]:
            print(f"  {repo['name']} - {repo['stars']} stars")

    if lang_totals:
        print()
        print("Top languages (by bytes):")
        sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)
        for lang, byte_count in sorted_langs[:5]:
            print(f"  {lang}: {byte_count:,} bytes")

    if monthly_commits:
        print()
        print("Recent commit activity:")
        for month, count in list(monthly_commits.items())[-6:]:
            print(f"  {month}: {count} commits")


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
        print(f"Using cached data for {username} (less than {CACHE_MAX_AGE_HOURS}h old).")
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

    print_summary(user, repos, rate_status, lang_totals, monthly_commits, top_repos)

    notify("Building visualization...")
    output_path = render.render_report(user, repos, chart_langs, chart_commits, top_repos, top_commit_repos, rate_status, daily_commits)
    print(f"\nReport saved: {output_path}")
    return output_path


def cmd_report(args):
    output_path = run_report(args.username, args.force)
    render.open_report(output_path)


def cmd_watch(args):
    cache.add_to_watchlist(args.username, args.interval)
    print(f"Watching {args.username}, checked every {args.interval}h.")


def cmd_unwatch(args):
    cache.remove_from_watchlist(args.username)
    print(f"Stopped watching {args.username}.")


def cmd_list(args):
    entries = cache.get_watchlist()
    if not entries:
        print("Watchlist is empty. Add someone with: nerdstalker watch <username>")
        return
    print(f"{'Username':<25} {'Interval':<12} {'Last checked'}")
    for e in entries:
        if e["last_checked_at"]:
            dt = datetime.fromisoformat(e["last_checked_at"])
            last = dt.strftime("%Y-%m-%d %H:%M")
        else:
            last = "never"
        print(f"{e['username']:<25} {e['interval_hours']}h{'':<9} {last}")


def cmd_check(args):
    due = cache.get_due_watchlist_entries()
    if not due:
        print("No watchlist entries due for a check right now.")
        return

    print(f"{len(due)} account(s) due for a check.")
    for entry in due:
        username = entry["username"]
        try:
            run_report(username, force=True)
            cache.mark_watchlist_checked(username)
        except NerdStalkerError as e:
            print(f"Skipped {username}: {e}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Turn GitHub usernames into personal analytics dashboards.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    report_parser = subparsers.add_parser("report", help="Generate a report for a username right now")
    report_parser.add_argument("username", help="GitHub username to analyze")
    report_parser.add_argument("--force", action="store_true", help="Ignore cache and refetch from GitHub")
    report_parser.set_defaults(func=cmd_report)

    watch_parser = subparsers.add_parser("watch", help="Add a username to the watchlist for periodic rechecking")
    watch_parser.add_argument("username", help="GitHub username to watch")
    watch_parser.add_argument("--interval", type=int, default=24, help="Hours between checks (default: 24)")
    watch_parser.set_defaults(func=cmd_watch)

    unwatch_parser = subparsers.add_parser("unwatch", help="Remove a username from the watchlist")
    unwatch_parser.add_argument("username", help="GitHub username to stop watching")
    unwatch_parser.set_defaults(func=cmd_unwatch)

    list_parser = subparsers.add_parser("list", help="Show everyone on the watchlist")
    list_parser.set_defaults(func=cmd_list)

    check_parser = subparsers.add_parser("check", help="Check and refresh any watchlist entries that are due")
    check_parser.set_defaults(func=cmd_check)

    args = parser.parse_args()
    cache.init_db()

    try:
        args.func(args)
    except NerdStalkerError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
