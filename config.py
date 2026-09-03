import os

# GitHub API
API_BASE_URL = "https://api.github.com"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")  # None if not set, fetch.py handles both cases
USER_AGENT = "nerdstalker (personal project)"

# Cache
DB_PATH = "cache.sqlite"
CACHE_MAX_AGE_HOURS = 24

# Fetch behavior
REQUEST_TIMEOUT_SECONDS = 10
MAX_REPOS_PER_USER = 100  # sane cap so one huge account doesn't hang the tool

# Output
OUTPUT_DIR = "output"
