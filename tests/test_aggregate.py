from nerdstalker import aggregate

def test_total_language_bytes():
    repos = [{"id": 1}, {"id": 2}]
    languages_by_repo = {
        1: {"Python": 100, "JavaScript": 50},
        2: {"Python": 200},
    }
    result = aggregate.total_language_bytes(repos, languages_by_repo)
    assert result == {"Python": 300, "JavaScript": 50}


def test_total_language_bytes_handles_missing_repo():
    repos = [{"id": 1}, {"id": 2}]
    languages_by_repo = {1: {"Python": 100}}  # repo 2 has no entry
    result = aggregate.total_language_bytes(repos, languages_by_repo)
    assert result == {"Python": 100}


def test_commits_per_month():
    repos = [{"id": 1}]
    commits_by_repo = {1: ["2026-01-05", "2026-01-20", "2026-02-01"]}
    result = aggregate.commits_per_month(repos, commits_by_repo)
    assert result == {"2026-01": 2, "2026-02": 1}


def test_commits_per_day():
    repos = [{"id": 1}, {"id": 2}]
    commits_by_repo = {
        1: ["2026-01-05", "2026-01-05", "2026-01-06"],
        2: ["2026-01-05"],
    }
    result = aggregate.commits_per_day(repos, commits_by_repo)
    assert result == {"2026-01-05": 3, "2026-01-06": 1}


def test_top_repos_by_stars():
    repos = [
        {"name": "a", "stars": 5},
        {"name": "b", "stars": 50},
        {"name": "c", "stars": 20},
    ]
    result = aggregate.top_repos_by_stars(repos, n=2)
    assert [r["name"] for r in result] == ["b", "c"]


def test_top_n_languages_collapses_rest_into_other():
    lang_totals = {"A": 100, "B": 90, "C": 80, "D": 70, "E": 60}
    result = aggregate.top_n_languages(lang_totals, n=3)
    assert result == {"A": 100, "B": 90, "C": 80, "Other": 130}


def test_top_n_languages_no_collapse_when_under_limit():
    lang_totals = {"A": 100, "B": 50}
    result = aggregate.top_n_languages(lang_totals, n=8)
    assert result == {"A": 100, "B": 50}
    assert "Other" not in result


def test_recent_months_only():
    monthly = {"2025-01": 5, "2025-02": 3, "2025-03": 8, "2025-04": 1}
    result = aggregate.recent_months_only(monthly, months=2)
    assert result == {"2025-03": 8, "2025-04": 1}


def test_commits_per_repo():
    repos = [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}]
    commits_by_repo = {1: ["x", "y", "z"], 2: ["x"]}
    result = aggregate.commits_per_repo(repos, commits_by_repo, n=10)
    assert result == [{"name": "a", "commits": 3}, {"name": "b", "commits": 1}]
