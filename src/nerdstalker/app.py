import json
import os
import threading
import logging
import webview
import webbrowser
import shutil
import subprocess
import sys

from nerdstalker import cache
from nerdstalker.report import run_report
from nerdstalker.exceptions import NerdStalkerError, OperationCancelled
from nerdstalker import aggregate
from nerdstalker import render
from nerdstalker import fetch
from nerdstalker.config import GITHUB_TOKEN as ENV_GITHUB_TOKEN
from nerdstalker.get_asset_path import get_asset_path
from pathlib import Path
from nerdstalker.logs import LOG_PATH, setup_logging, show_fatal_error

log = logging.getLogger("nerdstalker")

SOMETHING_WRONG = "Something went wrong. Details were saved to the Nerd Stalker log file."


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
        desktop_path = os.path.join(apps_dir, "nerdstalker.desktop")
        exec_path = os.environ.get("APPIMAGE")
        if not exec_path or not sys.platform.startswith("linux"):
            # Only self install for AppImage runs on Linux. Packaged installs
            # ship their own launcher, and dev runs must not write one.
            return

        # Skip everything, including the two slow subprocess calls, if it's
        # already installed and pointing at this exact binary.
        if os.path.exists(desktop_path):
            with open(desktop_path) as f:
                if f"Exec={exec_path}" in f.read():
                    return

        os.makedirs(apps_dir, exist_ok=True)
        os.makedirs(icons_dir, exist_ok=True)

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
        with open(desktop_path, "w") as f:
            f.write(desktop_content)
        os.chmod(desktop_path, 0o755)

        subprocess.run(["update-desktop-database", apps_dir], capture_output=True)
        subprocess.run(
            [
                "gtk-update-icon-cache",
                "-f",
                "-t",
                os.path.expanduser("~/.local/share/icons/hicolor"),
            ],
            capture_output=True,
        )
        print(f"Desktop integration installed, launcher points to: {exec_path}")
    except Exception as e:
        print(f"Desktop integration setup skipped: {e}")


class Api:
    def __init__(self, window, home_url):
        self.window = window
        self.home_url = home_url
        self._lock = threading.Lock()
        self._report_jobs = (
            {}
        )  # username -> job dict, tracks the "get full report" flow
        self._username_checks = (
            {}
        )  # username -> job dict, tracks the quick "Check" lookup
        self._check_cancel = (
            threading.Event()
        )  # bulk watchlist check, unrelated to the above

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

    # ---------- Logo ----------

    def get_logo_path(self):
        logo_file = get_asset_path(os.path.join("assets", "logo.png"))
        # Convert absolute path to a valid file URI for webview
        return Path(logo_file).as_uri()

    # ---------- Report jobs (backend-owned state, keyed by username) ----------

    def _set_report_job(self, username, **updates):
        with self._lock:
            job = self._report_jobs.setdefault(username, {})
            job.update(updates)

    def start_report(self, username, force=False):
        username = username.strip()
        if not username:
            return {"success": False, "error": "Enter a username first."}

        with self._lock:
            existing = self._report_jobs.get(username)
            if existing and existing.get("status") == "running":
                return {"success": True, "already_running": True}

        cancel_event = threading.Event()
        self._set_report_job(
            username,
            status="running",
            message="Starting...",
            error=None,
            summary=None,
            cancel_event=cancel_event,
        )
        threading.Thread(
            target=self._run_report_thread,
            args=(username, force, cancel_event),
            daemon=True,
        ).start()
        return {"success": True}

    def cancel_report(self, username):
        username = username.strip()
        with self._lock:
            job = self._report_jobs.get(username)
        if job and job.get("cancel_event"):
            job["cancel_event"].set()
        return {"success": True}

    def _run_report_thread(self, username, force, cancel_event):
        try:
            output_path = run_report(
                username,
                force=force,
                progress_callback=lambda msg: self._set_report_job(
                    username, message=msg
                ),
                cancel_event=cancel_event,
            )
            canonical_username = os.path.basename(output_path).replace(
                "_report.html", ""
            )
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
            self._set_report_job(
                username, status="done", message="Ready.", summary=summary
            )
        except OperationCancelled:
            self._set_report_job(username, status="cancelled", message="Cancelled.")
        except NerdStalkerError as e:
            self._set_report_job(username, status="error", message=str(e), error=str(e))
        except Exception as e:
            log.exception("Unexpected error in worker thread")
            msg = SOMETHING_WRONG
            self._set_report_job(username, status="error", message=msg, error=msg)

    def get_report_job(self, username):
        username = username.strip()
        with self._lock:
            job = self._report_jobs.get(username)
        if not job:
            return {"status": "none"}
        return {
            "status": job.get("status"),
            "message": job.get("message"),
            "summary": job.get("summary"),
            "error": job.get("error"),
        }

    def _navigate(self, url):
        # Navigating inside an API call destroys the page before pywebview can
        # deliver the return value to it, which raises a JavascriptException in
        # a worker thread. Defer the navigation until the call has returned.
        threading.Timer(0.05, self.window.load_url, args=(url,)).start()

    def open_report(self, path, theme):
        try:
            canonical_username = os.path.basename(path).replace("_report.html", "")
            cache.mark_profile_viewed(canonical_username)
            theme = "light" if theme == "light" else "dark"
            self._navigate(Path(path).resolve().as_uri() + f"#theme={theme}")
            return {"success": True}
        except NerdStalkerError as e:
            return {"success": False, "error": str(e)}
        except Exception:
            log.exception("Request from the page failed")
            return {"success": False, "error": SOMETHING_WRONG}

    def go_home(self):
        self._navigate(f"{self.home_url}#theme={self.get_theme()}")
        return {"success": True}

    # ---------- Quick Check (also a backend job, keyed by username) ----------

    def quick_check(self, username):
        username = username.strip()
        user = cache.get_cached_user(username)
        if not user:
            return {"exists": False}
        repos = cache.get_cached_repos(username)
        return {
            "exists": True,
            "last_fetched_relative": (
                humanize_ago(user["fetched_at"])
                if user.get("fetched_at")
                else "unknown"
            ),
            "analyzed_repos": len(repos),
        }

    def _set_check_job(self, username, **updates):
        with self._lock:
            job = self._username_checks.setdefault(username, {})
            job.update(updates)

    def check_username(self, username):
        username = username.strip()
        if not username:
            return {"success": True}
        self._set_check_job(username, status="running", info=None, error=None)
        threading.Thread(
            target=self._check_thread, args=(username,), daemon=True
        ).start()
        return {"success": True}

    def _check_thread(self, username):
        from nerdstalker.config import CACHE_MAX_AGE_HOURS

        try:
            stale = cache.is_stale(username, CACHE_MAX_AGE_HOURS)
            if not stale:
                user = cache.get_cached_user(username)
                repos = cache.get_cached_repos(username)
                info = {
                    "last_fetched_relative": (
                        humanize_ago(user["fetched_at"])
                        if user.get("fetched_at")
                        else "unknown"
                    ),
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
            self._set_check_job(username, status="done", info=info)
        except NerdStalkerError as e:
            self._set_check_job(username, status="error", error=str(e))
        except Exception as e:
            log.exception("Unexpected error in worker thread")
            self._set_check_job(username, status="error", error=SOMETHING_WRONG)

    def get_check_job(self, username):
        username = username.strip()
        with self._lock:
            job = self._username_checks.get(username)
        if not job:
            return {"status": "none"}
        return job

    # ---------- Watchlist (bulk check, unaffected by the above) ----------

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
            except Exception as e:
                log.exception("Unexpected error in worker thread")
                self._js_call("onCheckProgress", f"Skipped {username}: something went wrong")

        self._js_call("onCheckDone", f"Checked {checked} account(s).")

    # ---------- Profiles ----------

    def get_recently_fetched(self):
        return cache.get_recently_fetched()

    def get_recently_viewed(self):
        return cache.get_recently_viewed()

    def get_all_profiles(self):
        return cache.get_all_profiles_with_meta()

    def delete_profile(self, username):
        cache.delete_profile(username.strip())
        return {"success": True}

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
            subprocess.run(
                ["git", "clone", clone_url, target_path],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=True,
                capture_output=True,
                text=True,
            )
            return {"success": True, "path": target_path}
        except FileNotFoundError:
            return {"success": False, "error": "Git isn't installed on this computer. Install it from git-scm.com and try again."}
        except subprocess.CalledProcessError as e:
            log.error("Clone failed: %s", e.stderr)
            if "already exists" in e.stderr:
                return {"success": False, "error": "A folder with this name already exists there."}
            return {"success": False, "error": "Couldn't download this repository. Check your internet connection and try again."}

    # ---------- Comparison ----------

    def _build_compare_data(self, username):
        user = cache.get_cached_user(username)
        repos = cache.get_cached_repos(username)
        languages_by_repo = cache.get_languages_by_repo(repos)
        commits_by_repo = cache.get_commits_by_repo(repos)
        lang_totals = aggregate.top_n_languages(
            aggregate.total_language_bytes(repos, languages_by_repo), n=6
        )
        monthly_commits = aggregate.recent_months_only(
            aggregate.commits_per_month(repos, commits_by_repo), months=12
        )
        return {
            "user": user,
            "repos": repos,
            "lang_totals": lang_totals,
            "monthly_commits": monthly_commits,
        }

    def compare_profiles(self, username_a, username_b):
        try:
            data_a = self._build_compare_data(username_a)
            data_b = self._build_compare_data(username_b)
            theme = cache.get_setting("theme", "dark")

            # 1. Generate the comparison file (or raw HTML)
            output_path = render.render_comparison(data_a, data_b)
            theme = "light" if theme == "light" else "dark"
            self._navigate(Path(output_path).resolve().as_uri() + f"#theme={theme}")
            return {"success": True}
        except NerdStalkerError as e:
            return {"success": False, "error": str(e)}
        except Exception:
            log.exception("Request from the page failed")
            return {"success": False, "error": SOMETHING_WRONG}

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
        except NerdStalkerError as e:
            return {"success": False, "error": str(e)}
        except Exception:
            log.exception("Request from the page failed")
            return {"success": False, "error": SOMETHING_WRONG}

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


def _smoke_test(window):
    """CI hook (NERDSTALKER_SMOKE_TEST=1): prove the page loads and the Python to JS
    bridge answers, report the WebKit version, then exit with a status code."""
    import time

    code = 1

    def say(msg, flush=True):
        print(msg, flush=flush)
        out = os.environ.get("NERDSTALKER_SMOKE_OUT")
        if out:
            with open(out, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
    try:
        try:
            import gi
            from gi.repository import WebKit2

            say(f"SMOKE: WebKit2 typelib {WebKit2._version}", flush=True)
        except Exception as e:
            say(f"SMOKE: could not read WebKit version: {e}", flush=True)

        check = (
            "Boolean(window.pywebview && window.pywebview.api && "
            "window.pywebview.api.get_theme && document.getElementById('app-logo').naturalWidth > 0 && "
            "!document.getElementById('all-profiles-body').textContent.includes('Loading'))"
        )
        for _ in range(120):
            try:
                if window.evaluate_js(check) is True:
                    code = 0
                    break
            except Exception:
                pass
            time.sleep(0.5)
        say("SMOKE: " + ("OK, page loaded and JS bridge answered" if code == 0 else "FAILED, page or bridge not ready"), flush=True)
        if code == 0:
            code = 1
            user = {
                "name": "Smoke Test",
                "username": "nerdstalker-smoke",
                "avatar_url": "",
                "joined_at": "2020-01-01T00:00:00Z",
                "public_repos": 0,
            }
            report = render.render_report(user, [], {}, {}, [], [], "", {})
            try:
                Api(window, "").open_report(report, "light")
                check = "Boolean(document.body && document.body.classList.contains('light'))"
                for _ in range(60):
                    time.sleep(0.5)
                    try:
                        if window.evaluate_js(check) is True:
                            code = 0
                            break
                    except Exception:
                        pass
            finally:
                os.remove(report)
            say("SMOKE: " + ("OK, report opened with its theme" if code == 0 else "FAILED, report did not open"))
    finally:
        try:
            window.destroy()
        except Exception:
            pass
        os._exit(code)


def main():
    setup_logging()
    log.info("Starting Nerd Stalker on %s, Python %s", sys.platform, sys.version.split()[0])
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

    html_path = get_asset_path(os.path.join("templates", "app.html"))
    home_url = Path(html_path).as_uri()

    window = webview.create_window(
        "Nerd Stalker", f"{home_url}#theme={Api(None, home_url).get_theme()}", width=950, height=750, zoomable=False
    )
    api = Api(window, home_url)
    window.expose(
        api.get_theme,
        api.set_theme,
        api.start_report,
        api.cancel_report,
        api.get_report_job,
        api.open_report,
        api.go_home,
        api.add_watch,
        api.remove_watch,
        api.get_watchlist,
        api.start_check,
        api.cancel_check,
        api.get_recently_fetched,
        api.get_recently_viewed,
        api.get_all_profiles,
        api.delete_profile,
        api.clone_repo,
        api.quick_check,
        api.check_username,
        api.get_check_job,
        api.compare_profiles,
        api.get_github_status,
        api.set_github_token,
        api.clear_github_token,
        api.check_rate_limit,
        api.should_show_onboarding,
        api.dismiss_onboarding,
        api.open_external,
        api.get_logo_path,
    )

    smoke = os.environ.get("NERDSTALKER_SMOKE_TEST") == "1"
    try:
        webview.start(_smoke_test, window) if smoke else webview.start()
    except Exception as e:
        log.exception("The window failed to start")
        show_fatal_error(
            "Nerd Stalker could not start",
            f"The window could not be created: {e}\n\n"
            f"Details were saved to:\n{LOG_PATH}\n\n"
            "On Windows this usually means the Microsoft WebView2 Runtime is missing or damaged. "
            "Install it from https://go.microsoft.com/fwlink/p/?LinkId=2124703 and start the app again.",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
