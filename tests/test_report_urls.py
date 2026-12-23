from nerdstalker import app, cache


def test_report_url_uses_fragment_not_query(monkeypatch, tmp_path):
    # .NET on Windows treats "?" in a file URL as part of the filename
    monkeypatch.setattr(cache, "mark_profile_viewed", lambda name: None)
    api = app.Api(None, "")
    urls = []
    monkeypatch.setattr(api, "_navigate", urls.append)

    result = api.open_report(str(tmp_path / "octocat_report.html"), "light")

    assert result["success"]
    assert urls[0].endswith("octocat_report.html#theme=light")
    assert "?" not in urls[0]
