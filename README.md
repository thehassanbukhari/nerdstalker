# Nerd Stalker

A local desktop app that turns any GitHub username into a personal analytics dashboard, languages, commit activity, top repos, contribution heatmap, and more. Runs entirely on your own machine: no accounts, no server, no cloud.

Built this because I wanted a quick way to check in on what my nerd friends were building on GitHub without digging through profiles by hand, hence the name. It grew from a single-file script into a full CLI tool with scheduled watchlist tracking, and then into a real desktop app with its own GUI, cross-profile comparison, and repo cloning, all still running locally with nothing sent anywhere.

**Project Type:** Personal Project (Desktop, Linux)

**Portfolio:** [hassanbukhari.is-a.dev](https://hassanbukhari.is-a.dev/) <br>
**LinkedIn:** [Syed Hassan Ali Bukhari](https://www.linkedin.com/in/syedhassanalibukhari/)

## Features

- Full analytics dashboard for any public GitHub username: languages used, commit activity trend, GitHub-style contribution heatmap, top repos by stars, most active repos by commits, and follower/repo counts
- Two-phase report flow: a fast "Check" gives you last-fetched time and repo count before committing to a full fetch
- Watchlist with scheduled rechecking, hourly or daily, run manually or automated via cron, only refetches accounts that are actually due
- Profiles view with Recently Fetched, Recently Viewed, and a full searchable table of everyone you've looked up
- Side-by-side profile comparison using already-cached data, no extra API calls
- Clone any analyzed repo straight from its report via a native folder picker
- Light and dark theme, matches your OS theme on first run, remembered after that
- Optional GitHub personal access token for a higher rate limit (5000/hour instead of 60/hour), stored locally, never required
- Also available as a plain CLI (`nerdstalker report <username>`, `nerdstalker watch <username>`) for anyone who prefers the terminal over the GUI

## Download

Packaged as a self-contained Linux AppImage, no Python or dependencies required, works across current Debian/Ubuntu and Fedora-family desktops.

*(This repository is currently private. Release builds are shared directly rather than through GitHub Releases.)*

## Running from source

```bash
git clone https://github.com/TheHassanBukhari/nerdstalker.git
cd nerdstalker
pip install -e .
nerdstalker-app
```

See [SETUP.md](./SETUP.md) for full installation details, GitHub token setup, and CLI/watchlist usage.

## Built With

Python, pywebview (native OS WebKit rendering), SQLite, Chart.js, PyInstaller + AppImage for packaging

## Author

[Syed Hassan Ali Bukhari](https://hassanbukhari.is-a.dev/)

## License

Licensed under [GPLv3](./LICENSE).
