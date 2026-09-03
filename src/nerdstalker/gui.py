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
        self.root.geometry("650x550")

        cache.init_db()

        notebook = tb.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.report_frame = tb.Frame(notebook, padding=20)
        self.watchlist_frame = tb.Frame(notebook, padding=20)

        notebook.add(self.report_frame, text="Report")
        notebook.add(self.watchlist_frame, text="Watchlist")

        self._build_report_tab()
        self._build_watchlist_tab()

    # ---------- Report tab ----------

    def _build_report_tab(self):
        frame = self.report_frame

        tb.Label(frame, text="GitHub username", font=("", 11)).pack(anchor="w")

        self.username_entry = tb.Entry(frame, width=30)
        self.username_entry.pack(anchor="w", pady=(4, 12))
        self.username_entry.bind("<Return>", lambda event: self._on_get_report())

        self.get_report_btn = tb.Button(frame, text="Get Report", command=self._on_get_report, bootstyle="primary")
        self.get_report_btn.pack(anchor="w")

        self.status_label = tb.Label(frame, text="", bootstyle="secondary")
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
            self.root.after(0, self._on_report_success, output_path)
        except NerdStalkerError as e:
            self.root.after(0, self._on_report_error, str(e))

    def _on_report_success(self, output_path):
        self.status_label.config(text=f"Report saved: {output_path}")
        self.get_report_btn.config(state="normal")

    def _on_report_error(self, error_message):
        self.status_label.config(text="")
        self.get_report_btn.config(state="normal")
        messagebox.showerror("Error", error_message)

    # ---------- Watchlist tab ----------

    def _build_watchlist_tab(self):
        frame = self.watchlist_frame

        add_row = tb.Frame(frame)
        add_row.pack(fill="x", pady=(0, 12))

        tb.Label(add_row, text="Username:").pack(side="left")
        self.watch_username_entry = tb.Entry(add_row, width=20)
        self.watch_username_entry.pack(side="left", padx=(6, 12))

        tb.Label(add_row, text="Interval (hrs):").pack(side="left")
        self.watch_interval_entry = tb.Entry(add_row, width=6)
        self.watch_interval_entry.insert(0, "24")
        self.watch_interval_entry.pack(side="left", padx=(6, 12))

        tb.Button(add_row, text="Add", command=self._on_add_watch, bootstyle="success").pack(side="left")

        columns = ("username", "interval", "last_checked")
        self.watch_tree = tb.Treeview(frame, columns=columns, show="headings", height=12)
        self.watch_tree.heading("username", text="Username")
        self.watch_tree.heading("interval", text="Interval")
        self.watch_tree.heading("last_checked", text="Last checked")
        self.watch_tree.column("username", width=180)
        self.watch_tree.column("interval", width=100)
        self.watch_tree.column("last_checked", width=200)
        self.watch_tree.pack(fill="both", expand=True, pady=(0, 12))

        btn_row = tb.Frame(frame)
        btn_row.pack(fill="x")

        tb.Button(btn_row, text="Remove selected", command=self._on_remove_watch, bootstyle="danger-outline").pack(side="left")
        tb.Button(btn_row, text="Refresh list", command=self._refresh_watchlist, bootstyle="secondary-outline").pack(side="left", padx=(8, 0))

        self._refresh_watchlist()

    def _on_add_watch(self):
        username = self.watch_username_entry.get().strip()
        interval_text = self.watch_interval_entry.get().strip()

        if not username:
            messagebox.showwarning("Missing username", "Enter a GitHub username first.")
            return

        try:
            interval = int(interval_text)
            if interval < 1:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Invalid interval", "Interval must be a whole number of hours, 1 or more.")
            return

        cache.add_to_watchlist(username, interval)
        self.watch_username_entry.delete(0, "end")
        self._refresh_watchlist()

    def _on_remove_watch(self):
        selected = self.watch_tree.selection()
        if not selected:
            messagebox.showwarning("Nothing selected", "Select a row to remove first.")
            return

        username = self.watch_tree.item(selected[0], "values")[0]
        cache.remove_from_watchlist(username)
        self._refresh_watchlist()

    def _refresh_watchlist(self):
        for row in self.watch_tree.get_children():
            self.watch_tree.delete(row)

        for entry in cache.get_watchlist():
            last = entry["last_checked_at"] if entry["last_checked_at"] else "never"
            if last != "never":
                last = last[:16].replace("T", " ")
            self.watch_tree.insert("", "end", values=(entry["username"], f"{entry['interval_hours']}h", last))


def main():
    root = tb.Window(themename="darkly")
    app = NerdStalkerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
