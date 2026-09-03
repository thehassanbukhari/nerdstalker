import os
from pathlib import Path

# GitHub API
API_BASE_URL = "https://api.github.com"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
USER_AGENT = "nerdstalker (personal project)"

# Data directory, lives in the user's home, not tied to cwd
DATA_DIR = Path.home() / ".nerdstalker"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = str(DATA_DIR / "cache.sqlite")
OUTPUT_DIR = str(DATA_DIR / "output")

# Cache
CACHE_MAX_AGE_HOURS = 24

# Fetch behavior
REQUEST_TIMEOUT_SECONDS = 10
MAX_REPOS_PER_USER = 100
