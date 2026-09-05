import os
import threading
import webview

from nerdstalker import cache
from nerdstalker.cli import run_report
from nerdstalker.exceptions import NerdStalkerError


class Api:
    def __init__(self, window, home_url):
        self.window = window
        self.home_url = home_url

    def start_report(self, username):
        username = username.strip()
        if not username:
            self._push_status("Enter a username first.", error=True)
            return {"success": True}
        threading.Thread(target=self._run_report_thread, args=(username,), daemon=True).start()
        return {"success": True}

    def _run_report_thread(self, username):
        try:
            output_path = run_report(username, force=False, progress_callback=self._on_progress)
            self.window.load_url(f"file://{output_path}")
        except NerdStalkerError as e:
            self._push_status(str(e), error=True)

    def _on_progress(self, message):
        self._push_status(message)

    def _push_status(self, message, error=False):
        safe_msg = message.replace("\\", "\\\\").replace("'", "\\'")
        self.window.evaluate_js(f"updateStatus('{safe_msg}', {str(error).lower()})")

    def go_home(self):
        self.window.load_url(self.home_url)
        return {"success": True}

    def add_watch(self, username, interval):
        cache.add_to_watchlist(username.strip(), int(interval))
        return {"success": True}

    def remove_watch(self, username):
        cache.remove_from_watchlist(username.strip())
        return {"success": True}

    def get_watchlist(self):
        return cache.get_watchlist()

    def get_recent_profiles(self):
        return cache.get_all_cached_users()


def main():
    cache.init_db()

    html_path = os.path.join(os.path.dirname(__file__), "templates", "app.html")
    home_url = f"file://{html_path}"

    window = webview.create_window("Nerd Stalker", home_url, width=900, height=700)
    api = Api(window, home_url)
    window.expose(
        api.start_report, api.go_home, api.add_watch,
        api.remove_watch, api.get_watchlist, api.get_recent_profiles,
    )

    webview.start()


if __name__ == "__main__":
    main()
