import json
import os
import webbrowser
from datetime import datetime
from importlib.resources import files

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


def render_report(user, repos, lang_totals, monthly_commits, top_repos, top_commit_repos, rate_status, daily_commits):
    template_path = files("nerdstalker").joinpath("templates", "report.html")
    html = template_path.read_text(encoding="utf-8")

    total_stars = sum(r["stars"] for r in repos)

    replacements = {
        "__USER_NAME__": user["name"],
        "__USERNAME__": user["username"],
        "__AVATAR_URL__": user["avatar_url"],
        "__PROFILE_URL__": f"https://github.com/{user['username']}",
        "__JOINED_AT__": user["joined_at"][:10],
        "__JOINED_RELATIVE__": relative_time(user["joined_at"]),
        "__RATE_STATUS__": rate_status,
        "__PUBLIC_REPOS__": str(user["public_repos"]),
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

    for placeholder, value in replacements.items():
        html = html.replace(placeholder, value)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, f"{user['username']}_report.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    return output_path


def open_report(path):
    webbrowser.open(f"file://{os.path.abspath(path)}")
