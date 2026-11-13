from .config import DB_PATH
import sqlite3
from datetime import datetime, timedelta


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Users (
            username TEXT PRIMARY KEY,
            name TEXT,
            avatar_url TEXT,
            joined_at TEXT,
            public_repos INTEGER,
            fetched_at TEXT
        )
    """)

    # Schema migration: add last_viewed_at column if it doesn't exist
    try:
        cur.execute("ALTER TABLE Users ADD COLUMN last_viewed_at TEXT")
    except sqlite3.OperationalError:
        pass  # column already exists on databases created before this change

    # Schema migration: add followers column if it doesn't exist
    try:
        cur.execute("ALTER TABLE Users ADD COLUMN followers INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass  # column already exists on databases created before this change

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Repos (
            id INTEGER PRIMARY KEY,
            username TEXT,
            repo_name TEXT,
            stars INTEGER,
            fetched_at TEXT,
            FOREIGN KEY (username) REFERENCES Users(username)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Languages (
            repo_id INTEGER,
            language TEXT,
            bytes INTEGER,
            FOREIGN KEY (repo_id) REFERENCES Repos(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Commits (
            repo_id INTEGER,
            commit_date TEXT,
            FOREIGN KEY (repo_id) REFERENCES Repos(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Watchlist (
            username TEXT PRIMARY KEY,
            check_interval_hours INTEGER DEFAULT 24,
            last_checked_at TEXT,
            added_at TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    conn.commit()
    conn.close()


def is_stale(username, max_age_hours=24):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT fetched_at FROM Users WHERE username = ? COLLATE NOCASE", (username,))
    row = cur.fetchone()
    conn.close()

    if row is None:
        return True

    fetched_at = datetime.fromisoformat(row[0])
    return datetime.now() - fetched_at > timedelta(hours=max_age_hours)


def upsert_user(username, name, avatar_url, joined_at, public_repos, followers=0):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Users (username, name, avatar_url, joined_at, public_repos, followers, fetched_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(username) DO UPDATE SET
            name=excluded.name,
            avatar_url=excluded.avatar_url,
            joined_at=excluded.joined_at,
            public_repos=excluded.public_repos,
            followers=excluded.followers,
            fetched_at=excluded.fetched_at
    """, (username, name, avatar_url, joined_at, public_repos, followers, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def clear_user_data(username):
    """Wipe old repos/languages/commits for a user before clearing data."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        DELETE FROM Languages WHERE repo_id IN
        (SELECT id FROM Repos WHERE username = ?)
    """, (username,))
    cur.execute("""
        DELETE FROM Commits WHERE repo_id IN
        (SELECT id FROM Repos WHERE username = ?)
    """, (username,))
    cur.execute("DELETE FROM Repos WHERE username = ?", (username,))
    conn.commit()
    conn.close()


def replace_user_data(user, collected):
    """Replace a user's profile, repos, languages and commits in ONE transaction.

    collected is a list of (repo, languages_dict, commit_dates) tuples. Either
    everything is written or nothing is, so a failure never leaves a half
    cached profile behind.
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        username = user["username"]
        cur.execute("""
            INSERT INTO Users (username, name, avatar_url, joined_at, public_repos, followers, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                name=excluded.name,
                avatar_url=excluded.avatar_url,
                joined_at=excluded.joined_at,
                public_repos=excluded.public_repos,
                followers=excluded.followers,
                fetched_at=excluded.fetched_at
        """, (username, user["name"], user["avatar_url"], user["joined_at"],
              user["public_repos"], user.get("followers", 0), datetime.now().isoformat()))
        cur.execute("""
            DELETE FROM Languages WHERE repo_id IN
            (SELECT id FROM Repos WHERE username = ?)
        """, (username,))
        cur.execute("""
            DELETE FROM Commits WHERE repo_id IN
            (SELECT id FROM Repos WHERE username = ?)
        """, (username,))
        cur.execute("DELETE FROM Repos WHERE username = ?", (username,))
        now = datetime.now().isoformat()
        for repo, languages, commit_dates in collected:
            cur.execute("""
                INSERT OR REPLACE INTO Repos (id, username, repo_name, stars, fetched_at)
                VALUES (?, ?, ?, ?, ?)
            """, (repo["id"], username, repo["name"], repo["stars"], now))
            if languages:
                cur.executemany(
                    "INSERT INTO Languages (repo_id, language, bytes) VALUES (?, ?, ?)",
                    [(repo["id"], lang, n) for lang, n in languages.items()])
            if commit_dates:
                cur.executemany(
                    "INSERT INTO Commits (repo_id, commit_date) VALUES (?, ?)",
                    [(repo["id"], d) for d in commit_dates])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_repo(repo_id, username, repo_name, stars):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO Repos (id, username, repo_name, stars, fetched_at)
        VALUES (?, ?, ?, ?, ?)
    """, (repo_id, username, repo_name, stars, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def insert_languages(repo_id, languages_dict):
    conn = get_connection()
    cur = conn.cursor()
    for lang, byte_count in languages_dict.items():
        cur.execute("""
            INSERT INTO Languages (repo_id, language, bytes)
            VALUES (?, ?, ?)
        """, (repo_id, lang, byte_count))
    conn.commit()
    conn.close()


def insert_commits(repo_id, commit_dates):
    conn = get_connection()
    cur = conn.cursor()
    for date in commit_dates:
        cur.execute("""
            INSERT INTO Commits (repo_id, commit_date)
            VALUES (?, ?)
        """, (repo_id, date))
    conn.commit()
    conn.close()


def get_cached_user(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, name, avatar_url, joined_at, public_repos, fetched_at, followers
        FROM Users WHERE username = ? COLLATE NOCASE
    """, (username,))
    row = cur.fetchone()
    conn.close()

    if row is None:
        return None

    return {
        "username": row[0],
        "name": row[1],
        "avatar_url": row[2],
        "joined_at": row[3],
        "public_repos": row[4],
        "fetched_at": row[5],
        "followers": row[6],
    }


def get_cached_repos(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, repo_name, stars FROM Repos WHERE username = ? COLLATE NOCASE
    """, (username,))
    rows = cur.fetchall()
    conn.close()

    return [{"id": r[0], "name": r[1], "stars": r[2]} for r in rows]


def get_cached_languages(repo_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT language, bytes FROM Languages WHERE repo_id = ?
    """, (repo_id,))
    rows = cur.fetchall()
    conn.close()

    return {r[0]: r[1] for r in rows}


def get_cached_commit_dates(repo_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT commit_date FROM Commits WHERE repo_id = ?
    """, (repo_id,))
    rows = cur.fetchall()
    conn.close()

    return [r[0] for r in rows]


def get_languages_by_repo(repos):
    """repos: list of repo dicts (with 'id'). Returns {repo_id: {lang: bytes}}"""
    return {repo["id"]: get_cached_languages(repo["id"]) for repo in repos}


def get_commits_by_repo(repos):
    """repos: list of repo dicts (with 'id'). Returns {repo_id: [date, date, ...]}"""
    return {repo["id"]: get_cached_commit_dates(repo["id"]) for repo in repos}


def add_to_watchlist(username, interval_hours=24):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE Watchlist SET check_interval_hours = ? WHERE username = ? COLLATE NOCASE",
        (interval_hours, username),
    )
    if cur.rowcount == 0:
        cur.execute("""
            INSERT INTO Watchlist (username, check_interval_hours, last_checked_at, added_at)
            VALUES (?, ?, NULL, ?)
        """, (username, interval_hours, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def remove_from_watchlist(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM Watchlist WHERE username = ? COLLATE NOCASE", (username,))
    conn.commit()
    conn.close()


def get_watchlist():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT username, check_interval_hours, last_checked_at, added_at FROM Watchlist")
    rows = cur.fetchall()
    conn.close()
    return [
        {"username": r[0], "interval_hours": r[1], "last_checked_at": r[2], "added_at": r[3]}
        for r in rows
    ]


def mark_watchlist_checked(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE Watchlist SET last_checked_at = ? WHERE username = ? COLLATE NOCASE
    """, (datetime.now().isoformat(), username))
    conn.commit()
    conn.close()


def get_due_watchlist_entries():
    """Returns watchlist entries where enough time has passed since last check."""
    entries = get_watchlist()
    due = []
    for entry in entries:
        if entry["last_checked_at"] is None:
            due.append(entry)
            continue
        last_checked = datetime.fromisoformat(entry["last_checked_at"])
        if datetime.now() - last_checked > timedelta(hours=entry["interval_hours"]):
            due.append(entry)
    return due


def get_all_cached_users():
    """Returns every user ever fetched, most recently fetched first."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, name, avatar_url, fetched_at
        FROM Users
        ORDER BY fetched_at DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return [
        {"username": r[0], "name": r[1], "avatar_url": r[2], "fetched_at": r[3]}
        for r in rows
    ]


def mark_profile_viewed(username):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE Users SET last_viewed_at = ? WHERE username = ? COLLATE NOCASE", (datetime.now().isoformat(), username))
    conn.commit()
    conn.close()


def get_recently_fetched(limit=6):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, name, avatar_url, fetched_at FROM Users
        ORDER BY fetched_at DESC LIMIT ?
    """, (limit,))
    rows = cur.fetchall()
    conn.close()
    return [{"username": r[0], "name": r[1], "avatar_url": r[2], "fetched_at": r[3]} for r in rows]


def get_recently_viewed(limit=6):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, name, avatar_url, last_viewed_at FROM Users
        WHERE last_viewed_at IS NOT NULL
        ORDER BY last_viewed_at DESC LIMIT ?
    """, (limit,))
    rows = cur.fetchall()
    conn.close()
    return [{"username": r[0], "name": r[1], "avatar_url": r[2], "last_viewed_at": r[3]} for r in rows]


def get_all_profiles_with_meta():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT u.username, u.name, u.avatar_url, u.public_repos, u.fetched_at,
               COUNT(r.id) as analyzed_repos,
               COALESCE(SUM(r.stars), 0) as total_stars
        FROM Users u
        LEFT JOIN Repos r ON r.username = u.username
        GROUP BY u.username
        ORDER BY u.fetched_at DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "username": r[0], "name": r[1], "avatar_url": r[2],
            "public_repos": r[3], "fetched_at": r[4],
            "analyzed_repos": r[5], "total_stars": r[6],
        }
        for r in rows
    ]


def get_setting(key, default=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT value FROM Settings WHERE key = ?", (key,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else default


def set_setting(key, value):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO Settings (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value
    """, (key, value))
    conn.commit()
    conn.close()

def delete_profile(username):
    """Permanently remove a profile and all its cached data (repos, languages,
    commits). Deliberately leaves the Watchlist table alone: deleting cached
    report data is not the same as unwatching someone. If they're still on
    the watchlist, the next scheduled check will just refetch and repopulate
    them, worth knowing before you rely on delete to fully remove someone."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        DELETE FROM Languages WHERE repo_id IN
        (SELECT id FROM Repos WHERE username = ? COLLATE NOCASE)
    """, (username,))
    cur.execute("""
        DELETE FROM Commits WHERE repo_id IN
        (SELECT id FROM Repos WHERE username = ? COLLATE NOCASE)
    """, (username,))
    cur.execute("DELETE FROM Repos WHERE username = ? COLLATE NOCASE", (username,))
    cur.execute("DELETE FROM Users WHERE username = ? COLLATE NOCASE", (username,))
    conn.commit()
    conn.close()