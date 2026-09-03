# Setup Guide

Nerd Stalker turns a GitHub username into a personal analytics dashboard: languages used, commit activity, top repos, and more, rendered as a local HTML report. It also supports a watchlist, so you can track accounts on a schedule and get refreshed data automatically.

## Requirements

- Python 3.9 or newer
- pip
- A GitHub account (only needed if you want a higher rate limit, see below)

## Installation

Clone the repo and install it as a real command:

```bash
git clone https://github.com/TheHassanBukhari/nerdstalker.git
cd nerdstalker
pip install -e .
```

This installs a `nerdstalker` command you can run from anywhere, not just inside this folder. All data (cached results and generated reports) is stored in `~/.nerdstalker/`, separate from the source code.

Confirm it worked:

```bash
nerdstalker report octocat
```

This should fetch data for GitHub's own test account and open a report in your browser.

## GitHub rate limits, and why you want a token

Without authentication, GitHub allows 60 API requests per hour per IP address. This sounds like a lot until you realize a single user with 10 repos can use 20 to 30 requests in one run, since each repo needs separate calls for languages and commits. You will hit this limit fast, especially if your network shares an IP with other people (common with mobile data or some ISPs).

A free personal access token raises this to 5000 requests per hour. Setup takes about five minutes.

### Creating a token

1. Go to [github.com/settings/tokens](https://github.com/settings/tokens) while logged into GitHub.
2. Click **Generate new token**, then **Generate new token (classic)**.
3. Give it a name, something like `nerdstalker`.
4. Set an expiration, 90 days is a reasonable default. Avoid "no expiration" even for personal use, it is a bad habit.
5. Leave every scope checkbox unchecked. This tool only reads public data, no scopes are required.
6. Click **Generate token** and copy it immediately. GitHub only shows it once.

### Using the token

Set it as an environment variable, never paste it directly into code or commit it anywhere:

```bash
export GITHUB_TOKEN="ghp_your_token_here"
```

This only lasts for your current terminal session. To make it permanent, add the same line to your shell config file:

```bash
echo 'export GITHUB_TOKEN="ghp_your_token_here"' >> ~/.bashrc
source ~/.bashrc
```

(If you use zsh instead of bash, use `~/.zshrc` instead.)

Verify it is working:

```bash
python3 -c "import nerdstalker.fetch as fetch; r = fetch._get('https://api.github.com/rate_limit'); import json; print(json.dumps(r.json()['resources']['core'], indent=2))"
```

The `limit` field should show `5000`. If it still shows `60`, the environment variable was not picked up, double check it is exported in the terminal session you are actually running commands from.

## Basic usage

Generate a report for any public GitHub username:

```bash
nerdstalker report <username>
```

This checks a local cache first (data less than 24 hours old is reused instead of refetched). To force a fresh fetch regardless of cache age:

```bash
nerdstalker report <username> --force
```

## Watchlist: automatic tracking

You can add accounts to a watchlist and have them checked automatically on a schedule, without running anything manually.

Add someone:

```bash
nerdstalker watch <username> --interval 24
```

`--interval` is in hours. Default is 24 (once a day) if you leave it out. Use a smaller number for more frequent checks, for example `--interval 1` for hourly.

Remove someone:

```bash
nerdstalker unwatch <username>
```

See everyone on your list and when they were last checked:

```bash
nerdstalker list
```

Manually trigger a check right now (only accounts actually due get refetched, based on their interval):

```bash
nerdstalker check
```

### Automating checks with cron

Running `nerdstalker check` manually works, but the real point of a watchlist is automation. On Linux and macOS, use cron to run it every hour, the tool itself decides which accounts are actually due, so there is no harm in checking more often than needed.

Find where the command is installed:

```bash
which nerdstalker
```

Open your crontab:

```bash
crontab -e
```

Add this line, using the path from `which nerdstalker` above:
0 * * * * /path/to/nerdstalker check >> ~/.nerdstalker/watchlist.log 2>&1


This runs the check every hour and logs output to `~/.nerdstalker/watchlist.log`, since cron jobs run in the background with no visible terminal.

Verify cron itself is running (usually is by default on Linux):

```bash
systemctl status cron
```

## Data storage

All data lives in `~/.nerdstalker/`:

- `cache.sqlite`, the local database of fetched user, repo, language, and commit data
- `output/`, generated HTML reports
- `watchlist.log`, cron job output, if you set up automation

Nothing is stored inside the project folder itself, so you can update the code with `git pull` without touching your cached data.

## Known limitations

- Commit history per repo is capped at the most recent 500 commits, to avoid burning through rate limits on very large repositories. This means older months will undercount for high-activity accounts.
- The 60 requests/hour unauthenticated limit is shared per IP address, not per tool. If you are behind carrier-grade NAT or a shared network, other users on the same IP affect your quota too. Using a token avoids this entirely.
