# Nerd Stalker

A local desktop app that turns any GitHub username into a personal analytics dashboard: languages, commit activity, top repos, a contribution heatmap, and more. Runs on your own machine: no accounts, no server, no cloud.

Built this because I wanted a quick way to check in on what my nerd friends were building on GitHub without digging through profiles by hand, hence the name. It grew from a single file script into a CLI tool with scheduled watchlist tracking, and then into a real desktop app with its own GUI, cross profile comparison, and repo cloning, all still running locally.

**Project Type:** Personal Project (Desktop, Linux and Windows)

**Portfolio:** [hassanbukhari.is-a.dev](https://hassanbukhari.is-a.dev/) <br>
**LinkedIn:** [Syed Hassan Ali Bukhari](https://www.linkedin.com/in/syedhassanalibukhari/)

## Features

- Full analytics dashboard for any public GitHub username: languages used, commit activity trend, GitHub style contribution heatmap, top repos by stars, most active repos by commits, and follower and repo counts
- Two phase report flow: a fast "Check" shows the last fetched time and repo count before you commit to a full fetch
- Watchlist with a check interval per account, and a bulk check that only refetches accounts that are actually due
- Profiles view with Recently Fetched, Recently Viewed, and a full table of everyone you have looked up
- Side by side profile comparison using already cached data, no extra API calls
- Clone any analyzed repo straight from its report via a native folder picker
- Light and dark theme, matches your OS theme on first run and remembers your choice
- Optional GitHub personal access token for a higher rate limit (5000 per hour instead of 60), set up inside the app
- A failed or cancelled fetch never damages data you already have cached

## Download

Get the latest build from the [Releases page](https://github.com/thehassanbukhari/nerdstalker/releases). The repository is currently private, so you need to be signed in to GitHub with access to it.

### Windows 10 and 11

Download `NerdStalker-Setup-<version>.exe` and run it. It installs for your user only, no administrator rights needed.

- Windows may show "Windows protected your PC" because the installer is not code signed yet. Click **More info**, then **Run anyway**.
- The app needs the Microsoft WebView2 Runtime. It is already part of Windows 11 and most Windows 10 machines, and the installer installs it for you if it is missing (this step needs an internet connection).

### Linux (Debian, Ubuntu, Zorin and friends)

Download `nerdstalker_<version>_all.deb`, then:

```bash
sudo apt install ./nerdstalker_<version>_all.deb
```

apt installs the system libraries it needs (GTK and WebKit). The same package is tested in clean containers on Ubuntu 22.04 and 24.04 and Debian 12 and 13, and by hand on Zorin OS 17. Other distributions are not packaged yet, run from source instead.

### Check your download

Every release includes `SHA256SUMS.txt`. On Linux, run `sha256sum -c SHA256SUMS.txt` in the download folder. On Windows, run `Get-FileHash .\NerdStalker-Setup-<version>.exe` in PowerShell and compare the hash.

## GitHub token (optional but recommended)

Without a token GitHub allows 60 API requests per hour per IP address, and one account with 10 repos can use 20 to 30 requests. A free token raises that to 5000 per hour.

1. Go to [github.com/settings/tokens](https://github.com/settings/tokens) while logged in.
2. Click **Generate new token**, then **Generate new token (classic)**.
3. Name it `nerdstalker` and set an expiration. 90 days is a sensible default.
4. Leave every scope unchecked. Nerd Stalker only reads public data.
5. Copy the token and paste it into the app under **Settings** (the app also offers this on first run).

The token is stored in the app's local database on your machine, unencrypted, and is only ever sent to GitHub.

## Where your data lives

Everything is stored in `.nerdstalker` inside your home folder (on Windows `C:\Users\<you>\.nerdstalker`):

- `cache.sqlite`: cached profiles, settings and your watchlist
- `output/`: the generated HTML reports
- `nerdstalker.log`: the app log, useful when something goes wrong

Uninstalling the app does not delete this folder.

## Troubleshooting

- **Windows: the app does not start and a message mentions WebView2.** Install the [WebView2 Runtime](https://go.microsoft.com/fwlink/p/?LinkId=2124703) and start the app again.
- **Linux: the app does not start.** Make sure a WebKit library is installed: `sudo apt install gir1.2-webkit2-4.1` (or `gir1.2-webkit2-4.0` on older systems).
- **Anything else.** Open `nerdstalker.log` in the data folder above, it records errors from every part of the app.
- **Reports show no charts.** Report pages load Chart.js from a CDN, so they need an internet connection.

## Running from source

See [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) for setup, tests, packaging and the release process.

## Built With

Python, pywebview (native OS web view), SQLite, Chart.js, PyInstaller and Inno Setup for the Windows installer, dpkg for the Debian package, GitHub Actions for builds and tests.

## Contributors

Thanks to [icypajamas](https://github.com/icypajamas) for the first round of Windows path and icon fixes (PR #1).

## Author

[Syed Hassan Ali Bukhari](https://hassanbukhari.is-a.dev/)

## License

Licensed under [GPLv3](./LICENSE).
