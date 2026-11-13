import pytest

from nerdstalker import render


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(render, "OUTPUT_DIR", str(tmp_path))
    return tmp_path


def _user(name):
    return {
        "name": name,
        "username": "alice",
        "avatar_url": 'https://x.test/a.png" onerror="alert(1)',
        "joined_at": "2020-01-01T00:00:00Z",
        "public_repos": 1,
        "followers": 1,
    }


def _report(user, lang_totals=None):
    path = render.render_report(
        user, [{"name": "r", "stars": 1}], lang_totals or {}, {}, [], [], "ok", {}
    )
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_display_name_is_html_escaped(out):
    html = _report(_user("<img src=x onerror=alert(1)>"))
    assert "<img src=x onerror" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_avatar_cannot_break_out_of_attribute(out):
    html = _report(_user("Alice"))
    assert 'onerror="alert(1)' not in html


def test_name_containing_placeholder_stays_literal(out):
    html = _report(_user("__USERNAME__"))
    assert "<title>__USERNAME__ - Nerd Stalker Report</title>" in html


def test_json_cannot_close_script_tag(out):
    html = _report(_user("Alice"), lang_totals={"</script><b>": 5})
    assert "</script><b>" not in html
    assert "\\u003c/script\\u003e" in html


def test_comparison_fills_username_json(out):
    def side(username):
        return {
            "user": {"name": "N", "username": username, "avatar_url": "", "public_repos": 1, "followers": 0},
            "repos": [{"name": "r", "stars": 1}],
            "lang_totals": {},
            "monthly_commits": {},
        }

    path = render.render_comparison(side("alice"), side("bob"))
    with open(path, encoding="utf-8") as f:
        html = f.read()
    assert 'label: "alice"' in html
    assert 'label: "bob"' in html
    assert "__A_USERNAME_JSON__" not in html
