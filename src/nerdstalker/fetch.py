import logging
import math
import time

import requests
from requests.exceptions import ConnectionError, Timeout
from .config import API_BASE_URL, GITHUB_TOKEN, USER_AGENT, REQUEST_TIMEOUT_SECONDS, MAX_REPOS_PER_USER
from .exceptions import UserNotFoundError, RateLimitError, GitHubAPIError, EmptyRepositoryError, NetworkError


_last_response = None


def _headers():
    from . import cache
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = cache.get_setting("github_token") or GITHUB_TOKEN
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _hourly_limit_message(response):
    message = "You've reached GitHub's hourly limit."
    reset = response.headers.get("X-RateLimit-Reset")
    if reset:
        minutes = max(1, math.ceil((int(reset) - time.time()) / 60))
        clock = time.strftime("%I:%M %p", time.localtime(int(reset))).lstrip("0")
        unit = "minute" if minutes == 1 else "minutes"
        message += f" Try again at {clock} (in about {minutes} {unit})"
    else:
        message += " Try again in an hour"
    if "Authorization" not in _headers():
        message += ", or add a GitHub token in Settings for a much higher limit"
    return message + "."


def _get(url, params=None):
    global _last_response
    try:
        response = requests.get(url, headers=_headers(), params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    except ConnectionError:
        raise NetworkError("Could not reach GitHub. Check your internet connection.")
    except Timeout:
        raise NetworkError("Request to GitHub timed out. Check your internet connection and try again.")

    _last_response = response

    if response.status_code == 404:
        raise UserNotFoundError("We couldn't find that on GitHub. Check the username and try again.")

    if response.status_code == 409:
        raise EmptyRepositoryError(f"Repository is empty: {url}")

    if response.status_code in (403, 429):
        if response.headers.get("X-RateLimit-Remaining") == "0":
            raise RateLimitError(_hourly_limit_message(response))
        if response.status_code == 429 or "Retry-After" in response.headers:
            raise RateLimitError(
                "GitHub is asking us to slow down. Wait a few minutes and try again."
            )

    if response.status_code != 200:
        logging.getLogger("nerdstalker").warning("GitHub returned %s for %s", response.status_code, url)
        if response.status_code == 401:
            raise GitHubAPIError("GitHub rejected your token. Update or remove it in Settings.")
        if response.status_code >= 500:
            raise GitHubAPIError("GitHub is having problems right now. Try again in a few minutes.")
        raise GitHubAPIError("GitHub refused the request. Try again later.")

    return response


def get_rate_limit_remaining():
    if _last_response is None:
        return None
    return _last_response.headers.get("X-RateLimit-Remaining")


def get_rate_limit_status():
    resp = _get(f"{API_BASE_URL}/rate_limit")
    data = resp.json()["resources"]["core"]
    return {"limit": data["limit"], "remaining": data["remaining"]}


def get_user(username):
    resp = _get(f"{API_BASE_URL}/users/{username}")
    data = resp.json()
    return {
        "username": data["login"],
        "name": data.get("name") or data["login"],
        "avatar_url": data["avatar_url"],
        "joined_at": data["created_at"],
        "public_repos": data["public_repos"],
        "followers": data.get("followers", 0),
    }


def get_repos(username):
    repos = []
    page = 1
    while len(repos) < MAX_REPOS_PER_USER:
        resp = _get(
            f"{API_BASE_URL}/users/{username}/repos",
            params={"per_page": 100, "page": page, "sort": "updated"},
        )
        batch = resp.json()
        if not batch:
            break
        for r in batch:
            if r.get("fork"):
                continue  # skip forks, we only care about original work
            repos.append({
                "id": r["id"],
                "name": r["name"],
                "stars": r["stargazers_count"],
            })
        page += 1
    return repos[:MAX_REPOS_PER_USER]


def get_languages(username, repo_name):
    resp = _get(f"{API_BASE_URL}/repos/{username}/{repo_name}/languages")
    return resp.json()  # already in the {"Python": 4213, ...} shape we decided on


def get_commit_dates(username, repo_name):
    dates = []
    page = 1
    while True:
        try:
            resp = _get(
                f"{API_BASE_URL}/repos/{username}/{repo_name}/commits",
                params={"per_page": 100, "page": page},
            )
        except EmptyRepositoryError:
            return []

        batch = resp.json()
        if not batch:
            break
        for commit in batch:
            commit_date = commit["commit"]["author"]["date"][:10]  # trim to YYYY-MM-DD
            dates.append(commit_date)
        page += 1
        if page > 5:  # cap at 500 commits per repo, enough for a chart, avoids runaway loops on huge repos
            break
    return dates
