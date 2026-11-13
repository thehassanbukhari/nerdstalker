import json
import re
from html import escape as html_escape
import os
import sys
import webbrowser
from datetime import datetime
from importlib.resources import files
from nerdstalker.get_asset_path import get_asset_path
from pathlib import Path

from .config import OUTPUT_DIR


def relative_time(date_str):
    joined = datetime.strptime(date_str[:10], "%Y-%m-%d")
    days = (datetime.now() - joined).days
    years = days // 365
    if years >= 1:
        return f"{years} year{'s' if years != 1 else ''} ago"
    months = days // 30
    if months >= 1:
        return f"{months} month{'s' if months != 1 else ''} ago"
    return f"{days} day{'s' if days != 1 else ''} ago"


_PLACEHOLDER = re.compile(r"__[A-Z][A-Z_]*__")


def _script_safe(json_text):
    """Make JSON safe to embed inside a <script> block."""
    return (
        json_text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _substitute(html, replacements):
    """Single pass placeholder fill. Values are escaped for where they land and
    inserted text is never scanned again, so data cannot inject markup or
    other placeholders. Keys ending in _JSON__ hold JSON for script blocks."""

    def pick(match):
        key = match.group(0)
        if key not in replacements:
            return key
        value = replacements[key]
        if key.endswith("_JSON__"):
            return _script_safe(value)
        return html_escape(str(value), quote=True)

    return _PLACEHOLDER.sub(pick, html)


def render_report(user, repos, lang_totals, monthly_commits, top_repos, top_commit_repos, rate_status, daily_commits):
    template_path = get_asset_path(os.path.join("templates", "report.html"))
    with open(template_path, "r", encoding="utf-8") as f:
        html = f.read()

    total_stars = sum(r["stars"] for r in repos)

    replacements = {
        "__USER_NAME__": user["name"],
        "__USERNAME__": user["username"],
        "__USERNAME_JSON__": json.dumps(user["username"]),
        "__AVATAR_URL__": user["avatar_url"],
        "__PROFILE_URL__": f"https://github.com/{user['username']}",
        "__JOINED_AT__": user["joined_at"][:10],
        "__JOINED_RELATIVE__": relative_time(user["joined_at"]),
        "__RATE_STATUS__": rate_status,
        "__PUBLIC_REPOS__": str(user["public_repos"]),
        "__FOLLOWERS__": f"{user.get('followers', 0):,}",
        "__ANALYZED_REPOS__": str(len(repos)),
        "__TOTAL_STARS__": f"{total_stars:,}",
        "__GENERATED_AT__": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "__LANGUAGE_JSON__": json.dumps(lang_totals),
        "__COMMIT_JSON__": json.dumps(monthly_commits),
        "__TOP_REPOS_JSON__": json.dumps(top_repos),
        "__TOP_COMMIT_REPOS_JSON__": json.dumps(top_commit_repos),
        "__ALL_REPOS_JSON__": json.dumps([{"name": r["name"], "stars": r["stars"]} for r in repos]),
        "__DAILY_COMMITS_JSON__": json.dumps(daily_commits),
    }

    html = _substitute(html, replacements)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, f"{user['username']}_report.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    return os.path.abspath(output_path)


def render_comparison(data_a, data_b):
    template_path = get_asset_path(os.path.join("templates", "compare.html"))
    with open(template_path, "r", encoding="utf-8") as f:
        html = f.read()

    def summarize(data):
        total_stars = sum(r["stars"] for r in data["repos"])
        return {
            "name": data["user"]["name"],
            "username": data["user"]["username"],
            "avatar_url": data["user"]["avatar_url"],
            "public_repos": data["user"]["public_repos"],
            "followers": data["user"].get("followers", 0),
            "analyzed_repos": len(data["repos"]),
            "total_stars": total_stars,
        }

    a = summarize(data_a)
    b = summarize(data_b)

    replacements = {
        "__A_USERNAME_JSON__": json.dumps(a["username"]), "__B_USERNAME_JSON__": json.dumps(b["username"]),
        "__A_NAME__": a["name"], "__A_USERNAME__": a["username"], "__A_AVATAR__": a["avatar_url"],
        "__A_PUBLIC_REPOS__": str(a["public_repos"]), "__A_ANALYZED__": str(a["analyzed_repos"]),
        "__A_STARS__": f"{a['total_stars']:,}", "__A_FOLLOWERS__": f"{a['followers']:,}",
        "__B_NAME__": b["name"], "__B_USERNAME__": b["username"], "__B_AVATAR__": b["avatar_url"],
        "__B_PUBLIC_REPOS__": str(b["public_repos"]), "__B_ANALYZED__": str(b["analyzed_repos"]),
        "__B_STARS__": f"{b['total_stars']:,}", "__B_FOLLOWERS__": f"{b['followers']:,}",
        "__A_LANG_JSON__": json.dumps(data_a["lang_totals"]),
        "__B_LANG_JSON__": json.dumps(data_b["lang_totals"]),
        "__A_COMMITS_JSON__": json.dumps(data_a["monthly_commits"]),
        "__B_COMMITS_JSON__": json.dumps(data_b["monthly_commits"]),
        "__GENERATED_AT__": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    html = _substitute(html, replacements)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, f"compare_{a['username']}_vs_{b['username']}.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    return os.path.abspath(output_path)


def open_report(path):
    file_uri = Path(os.path.abspath(path)).as_uri()
    webbrowser.open(file_uri)
