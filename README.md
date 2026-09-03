# Nerd Stalker

See [SETUP.md](SETUP.md) for installation, token setup, and watchlist usage.

A local, installable desktop app that fetches a GitHub user's public data
and turns it into a visual analytics dashboard, languages used, commit
activity, repo stats, stars.

No server, no paid APIs, no web framework. Built entirely from scratch
using the Python standard library plus SQLite for caching and Chart.js
(via CDN) for the frontend.

## Status

Work in progress.

## Usage

    python nerdstalker.py <github-username>

## Requirements

- Python 3
- Internet connection (for fetching GitHub data)
