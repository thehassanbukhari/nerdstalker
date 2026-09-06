import json
import os
import threading
import webview
import webbrowser
import shutil
import subprocess
import sys

from nerdstalker import cache
from nerdstalker.cli import run_report
from nerdstalker.exceptions import NerdStalkerError, OperationCancelled
from nerdstalker import aggregate
from nerdstalker import render
from nerdstalker import fetch
from nerdstalker.config import GITHUB_TOKEN as ENV_GITHUB_TOKEN


def humanize_ago(iso_str):
    from datetime import datetime
    dt = datetime.fromisoformat(iso_str)
    seconds = (datetime.now() - dt).total_seconds()

    if seconds < 60:
        return "just now"
    minutes = int(seconds // 60)
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = int(minutes // 60)
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = int(hours // 24)
    return f"{days} day{'s' if days != 1 else ''} ago"


def install_desktop_integration():
    try:
        from importlib.resources import files

        apps_dir = os.path.expanduser("~/.local/share/applications")
        icons_dir = os.path.expanduser("~/.local/share/icons/hicolor/256x256/apps")
        os.makedirs(apps_dir, exist_ok=True)
        os.makedirs(icons_dir, exist_ok=True)

        # Prefer the AppImage's own path so the launcher survives it being moved/renamed
        exec_path = os.environ.get("APPIMAGE") or sys.executable

        icon_src = str(files("nerdstalker").joinpath("assets", "icon.png"))
        icon_dest = os.path.join(icons_dir, "nerdstalker.png")
        shutil.copyfile(icon_src, icon_dest)

        desktop_content = f"""[Desktop Entry]
Type=Application
Name=Nerd Stalker
Exec={exec_path}
Icon=nerdstalker
Categories=Development;Utility;
StartupWMClass=nerdstalker
Terminal=false
"""
        desktop_path = os.path.join(apps_dir, "nerdstalker.desktop")
        with open(desktop_path, "w") as f:
            f.write(desktop_content)
        os.chmod(desktop_path, 0o755)

        # Best-effort cache refresh, safe to fail silently if these tools aren't present
        subprocess.run(["update-desktop-database", apps_dir], capture_output=True)
        subprocess.run(
            ["gtk-update-icon-cache", "-f", "-t", os.path.expanduser("~/.local/share/icons/hicolor")],
            capture_output=True,
        )
        print(f"Desktop integration installed, launcher points to: {exec_path}")
    except Exception as e:
        print(f"Desktop integration setup skipped: {e}")


class Api:
    def __init__(self, window, home_url):
        self.window = window
        self.home_url = home_url
        self._report_cancel = threading.Event()
        self._check_cancel = threading.Event()

    def _push_status(self, message, error=False):
        safe_msg = message.replace("\\", "\\\\").replace("'", "\\'")
        self.window.evaluate_js(f"updateStatus('{safe_msg}', {str(error).lower()})")

    def _js_call(self, func_name, message=""):
        safe = message.replace("\\", "\\\\").replace("'", "\\'")
        self.window.evaluate_js(f"{func_name}('{safe}')")

    # ---------- Theme ----------

    def get_theme(self):
        stored = cache.get_setting("theme")
        if stored:
            return stored
        try:
            import darkdetect
            return "dark" if darkdetect.isDark() else "light"
        except Exception:
            return "dark"

    def set_theme(self, theme):
        cache.set_setting("theme", theme)
        return {"success": True}

    # ---------- Report ----------

    def start_report(self, username, force=False):
        username = username.strip()
        if not username:
            self._push_status("Enter a username first.", error=True)
            return {"success": True}
        self._report_cancel.clear()
        threading.Thread(target=self._run_report_thread, args=(username, force), daemon=True).start()
        return {"success": True}

    def cancel_report(self):
        self._report_cancel.set()
        return {"success": True}

    def _run_report_thread(self, username, force):
        try:
            output_path = run_report(
                username, force=force,
                progress_callback=lambda msg: self._push_status(msg),
                cancel_event=self._report_cancel,
            )
            canonical_username = os.path.basename(output_path).replace("_report.html", "")
            user = cache.get_cached_user(canonical_username)
            repos = cache.get_cached_repos(canonical_username)
            total_stars = sum(r["stars"] for r in repos)

            summary = {
                "username": user["username"],
                "name": user["name"],
                "avatar_url": user["avatar_url"],
                "public_repos": user["public_repos"],
                "analyzed_repos": len(repos),
                "total_stars": total_stars,
                "output_path": output_path,
            }
            self.window.evaluate_js(f"onReportReady({json.dumps(summary)})")
        except OperationCancelled:
            self._js_call("onReportCancelled")
        except NerdStalkerError as e:
            self._push_status(str(e), error=True)

    def open_report(self, path, theme):
        canonical_username = os.path.basename(path).replace("_report.html", "")
        cache.mark_profile_viewed(canonical_username)
        self.window.load_url(f"file://{path}?theme={theme}")
        return {"success": True}

    def go_home(self):
        self.window.load_url(self.home_url)
        return {"success": True}

    # ---------- Quick Check ----------

    def quick_check(self, username):
        username = username.strip()
        user = cache.get_cached_user(username)
        if not user:
            return {"exists": False}
        repos = cache.get_cached_repos(username)
        return {
            "exists": True,
            "last_fetched_relative": humanize_ago(user["fetched_at"]) if user.get("fetched_at") else "unknown",
            "analyzed_repos": len(repos),
        }

    def check_username(self, username):
        username = username.strip()
        if not username:
            return {"success": True}
        threading.Thread(target=self._check_thread, args=(username,), daemon=True).start()
        return {"success": True}

    def _check_thread(self, username):
        from nerdstalker.config import CACHE_MAX_AGE_HOURS

        try:
            stale = cache.is_stale(username, CACHE_MAX_AGE_HOURS)
            if not stale:
                user = cache.get_cached_user(username)
                repos = cache.get_cached_repos(username)
                info = {
                    "last_fetched_relative": humanize_ago(user["fetched_at"]) if user.get("fetched_at") else "unknown",
                    "analyzed_repos": len(repos),
                    "cached": True,
                }
            else:
                live_user = fetch.get_user(username)
                live_repos = fetch.get_repos(live_user["username"])
                info = {
                    "last_fetched_relative": "never fully fetched",
                    "analyzed_repos": len(live_repos),
                    "cached": False,
                }
            self.window.evaluate_js(f"onCheckInfo({json.dumps(info)})")
        except NerdStalkerError as e:
            safe = str(e).replace("\\", "\\\\").replace("'", "\\'")
            self.window.evaluate_js(f"onCheckError('{safe}')")

    # ---------- Watchlist ----------

    def add_watch(self, username, interval):
        cache.add_to_watchlist(username.strip(), int(interval))
        return {"success": True}

    def remove_watch(self, username):
        cache.remove_from_watchlist(username.strip())
        return {"success": True}

    def get_watchlist(self):
        return cache.get_watchlist()

    def start_check(self):
        self._check_cancel.clear()
        threading.Thread(target=self._run_check_thread, daemon=True).start()
        return {"success": True}

    def cancel_check(self):
        self._check_cancel.set()
        return {"success": True}

    def _run_check_thread(self):
        due = cache.get_due_watchlist_entries()
        if not due:
            self._js_call("onCheckDone", "No accounts due for a check right now.")
            return

        checked = 0
        for entry in due:
            if self._check_cancel.is_set():
                self._js_call("onCheckDone", f"Stopped after {checked} account(s).")
                return
            username = entry["username"]
            try:
                self._js_call("onCheckProgress", f"Checking {username}...")
                run_report(username, force=True, cancel_event=self._check_cancel)
                cache.mark_watchlist_checked(username)
                checked += 1
            except OperationCancelled:
                self._js_call("onCheckDone", f"Stopped after {checked} account(s).")
                return
            except NerdStalkerError as e:
                self._js_call("onCheckProgress", f"Skipped {username}: {e}")

        self._js_call("onCheckDone", f"Checked {checked} account(s).")

    # ---------- Profiles ----------

    def get_recently_fetched(self):
        return cache.get_recently_fetched()

    def get_recently_viewed(self):
        return cache.get_recently_viewed()

    def get_all_profiles(self):
        return cache.get_all_profiles_with_meta()

    # ---------- Repos ----------

    def clone_repo(self, username, repo_name):
        import subprocess

        folder = self.window.create_file_dialog(webview.FOLDER_DIALOG)
        if not folder:
            return {"success": False, "error": "No folder selected."}

        dest_dir = folder[0] if isinstance(folder, (list, tuple)) else folder
        clone_url = f"https://github.com/{username}/{repo_name}.git"
        target_path = os.path.join(dest_dir, repo_name)

        try:
            subprocess.run(["git", "clone", clone_url, target_path], check=True, capture_output=True, text=True)
            return {"success": True, "path": target_path}
        except FileNotFoundError:
            return {"success": False, "error": "git is not installed or not on PATH."}
        except subprocess.CalledProcessError as e:
            return {"success": False, "error": e.stderr.strip() or "Clone failed."}

    # ---------- Comparison ----------

    def _build_compare_data(self, username):
        user = cache.get_cached_user(username)
        repos = cache.get_cached_repos(username)
        languages_by_repo = cache.get_languages_by_repo(repos)
        commits_by_repo = cache.get_commits_by_repo(repos)
        lang_totals = aggregate.top_n_languages(aggregate.total_language_bytes(repos, languages_by_repo), n=6)
        monthly_commits = aggregate.recent_months_only(aggregate.commits_per_month(repos, commits_by_repo), months=12)
        return {"user": user, "repos": repos, "lang_totals": lang_totals, "monthly_commits": monthly_commits}

    def compare_profiles(self, username_a, username_b):
        try:
            data_a = self._build_compare_data(username_a)
            data_b = self._build_compare_data(username_b)
            theme = cache.get_setting("theme", "dark")
            output_path = render.render_comparison(data_a, data_b)
            self.window.load_url(f"file://{output_path}?theme={theme}")
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ---------- Token & Onboarding ----------

    def get_github_status(self):
        has_token = bool(cache.get_setting("github_token")) or bool(ENV_GITHUB_TOKEN)
        return {"has_token": has_token}

    def set_github_token(self, token):
        cache.set_setting("github_token", token.strip())
        return {"success": True}

    def clear_github_token(self):
        cache.set_setting("github_token", "")
        return {"success": True}

    def check_rate_limit(self):
        try:
            status = fetch.get_rate_limit_status()
            return {"success": True, **status}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def should_show_onboarding(self):
        dismissed = cache.get_setting("onboarding_dismissed") == "true"
        has_token = bool(cache.get_setting("github_token")) or bool(ENV_GITHUB_TOKEN)
        return {"show": (not has_token) and (not dismissed)}

    def dismiss_onboarding(self):
        cache.set_setting("onboarding_dismissed", "true")
        return {"success": True}

    def open_external(self, url):
        webbrowser.open(url)
        return {"success": True}


def main():
    cache.init_db()
    install_desktop_integration()

    from importlib.resources import files

    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, GLib
        icon_path = str(files("nerdstalker").joinpath("assets", "icon.png"))
        print(f"Setting window icon from: {icon_path}")
        Gtk.Window.set_default_icon_from_file(icon_path)
        GLib.set_prgname("nerdstalker")
        print("Icon set successfully")
    except Exception as e:
        print(f"Icon setup failed: {e}")

    html_path = str(files("nerdstalker").joinpath("templates", "app.html"))
    home_url = f"file://{html_path}"

    window = webview.create_window("Nerd Stalker", home_url, width=950, height=750, zoomable=False)
    api = Api(window, home_url)
    window.expose(
        api.get_theme, api.set_theme,
        api.start_report, api.cancel_report, api.open_report, api.go_home,
        api.add_watch, api.remove_watch, api.get_watchlist,
        api.start_check, api.cancel_check,
        api.get_recently_fetched, api.get_recently_viewed, api.get_all_profiles,
        api.clone_repo, api.quick_check, api.check_username,
        api.compare_profiles,
        api.get_github_status, api.set_github_token, api.clear_github_token,
        api.check_rate_limit, api.should_show_onboarding, api.dismiss_onboarding,
        api.open_external,
    )

    webview.start()


if __name__ == "__main__":
    main()
