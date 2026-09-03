import ttkbootstrap as tb
from ttkbootstrap.constants import *
from tkinter import messagebox
import threading

from . import cache
from .cli import run_report
from .exceptions import NerdStalkerError


class NerdStalkerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Nerd Stalker")
        self.root.geometry("600x500")

        cache.init_db()
        self._build_report_tab()

    def _build_report_tab(self):
        frame = tb.Frame(self.root, padding=20)
        frame.pack(fill="both", expand=True)

        tb.Label(frame, text="GitHub username", font=("", 11)).pack(anchor="w")

        self.username_entry = tb.Entry(frame, width=30)
        self.username_entry.pack(anchor="w", pady=(4, 12))
        self.username_entry.bind("<Return>", lambda event: self._on_get_report())

        self.get_report_btn = tb.Button(frame, text="Get Report", command=self._on_get_report)
        self.get_report_btn.pack(anchor="w")

        self.status_label = tb.Label(frame, text="", foreground="gray")
        self.status_label.pack(anchor="w", pady=(12, 0))

    def _on_get_report(self):
        username = self.username_entry.get().strip()
        if not username:
            messagebox.showwarning("Missing username", "Enter a GitHub username first.")
            return

        self.get_report_btn.config(state="disabled")
        self.status_label.config(text=f"Fetching {username}...")

        thread = threading.Thread(target=self._fetch_report, args=(username,))
        thread.start()

    def _fetch_report(self, username):
        try:
            from . import render
            output_path = run_report(username, force=False)
            render.open_report(output_path)
            self.root.after(0, self._on_success, output_path)
        except NerdStalkerError as e:
            self.root.after(0, self._on_error, str(e))

    def _on_success(self, output_path):
        self.status_label.config(text=f"Report saved: {output_path}")
        self.get_report_btn.config(state="normal")

    def _on_error(self, error_message):
        self.status_label.config(text="")
        self.get_report_btn.config(state="normal")
        messagebox.showerror("Error", error_message)


def main():
    root = tb.Window(themename="darkly")
    app = NerdStalkerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
