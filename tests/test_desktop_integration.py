from nerdstalker import app


def test_no_launcher_written_without_appimage(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("APPIMAGE", raising=False)
    app.install_desktop_integration()
    assert not (tmp_path / ".local").exists()
