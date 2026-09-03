import argparse
import sys

import cache
import fetch
import aggregate
import render
from config import CACHE_MAX_AGE_HOURS
from exceptions import NerdStalkerError


def fetch_and_store(username):
    print(f"Fetching fresh data for {username}...")

    user = fetch.get_user(username)
    cache.upsert_user(**user)

    cache.clear_user_data(username)

    repos = fetch.get_repos(username)
    for repo in repos:
        cache.insert_repo(repo["id"], username, repo["name"], repo["stars"])

        languages = fetch.get_languages(username, repo["name"])
        if languages:
            cache.insert_languages(repo["id"], languages)

        commit_dates = fetch.get_commit_dates(username, repo["name"])
        if commit_dates:
            cache.insert_commits(repo["id"], commit_dates)

    return user, repos


def print_summary(user, repos, rate_status):
    languages_by_repo = cache.get_languages_by_repo(repos)
    commits_by_repo = cache.get_commits_by_repo(repos)

    lang_totals = aggregate.total_language_bytes(repos, languages_by_repo)
    monthly_commits = aggregate.commits_per_month(repos, commits_by_repo)
    top_repos = aggregate.top_repos_by_stars(repos, n=3)

    print()
    print(f"{user['name']} (@{user['username']})")
    print(f"Joined GitHub: {user['joined_at'][:10]}")
    print(f"Public repos: {user['public_repos']}")
    print(f"Repos analyzed (excluding forks): {len(repos)}")
    print(f"Data source: {rate_status}")

    if top_repos:
        print()
        print("Top repos by stars:")
        for repo in top_repos:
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


def main():
    parser = argparse.ArgumentParser(description="Turn a GitHub username into a personal analytics summary.")
    parser.add_argument("username", help="GitHub username to analyze")
    parser.add_argument("--force", action="store_true", help="Ignore cache and refetch from GitHub")
    args = parser.parse_args()

    cache.init_db()

    try:
        if args.force or cache.is_stale(args.username, CACHE_MAX_AGE_HOURS):
            user, repos = fetch_and_store(args.username)
            remaining = fetch.get_rate_limit_remaining()
            rate_status = f"{remaining} API requests left this hour" if remaining else "Fetched live"
        else:
            print(f"Using cached data for {args.username} (less than {CACHE_MAX_AGE_HOURS}h old).")
            user = cache.get_cached_user(args.username)
            repos = cache.get_cached_repos(args.username)
            rate_status = "Loaded from cache, no API requests used"

        print_summary(user, repos, rate_status)

        languages_by_repo = cache.get_languages_by_repo(repos)
        commits_by_repo = cache.get_commits_by_repo(repos)
        lang_totals = aggregate.total_language_bytes(repos, languages_by_repo)
        monthly_commits = aggregate.commits_per_month(repos, commits_by_repo)
        top_repos = aggregate.top_repos_by_stars(repos, n=5)
        top_commit_repos = aggregate.commits_per_repo(repos, commits_by_repo, n=10)

        chart_langs = aggregate.top_n_languages(lang_totals, n=8)
        chart_commits = aggregate.recent_months_only(monthly_commits, months=12)

        output_path = render.render_report(user, repos, chart_langs, chart_commits, top_repos, top_commit_repos, rate_status)
        print(f"\nReport saved: {output_path}")
        render.open_report(output_path)

    except NerdStalkerError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
