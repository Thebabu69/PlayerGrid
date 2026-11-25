def test_open_url_uses_brave_private_new_window(monkeypatch):
    from src.runtime import browser

    launched = []
    monkeypatch.setattr(
        browser.shutil,
        "which",
        lambda name: r"C:\Browser\brave.exe" if name == "brave" else None,
    )
    monkeypatch.setattr(
        browser.subprocess,
        "Popen",
        lambda command: launched.append(command),
    )

    assert browser.open_url("http://127.0.0.1:8001", private=True) is True
    assert launched == [
        [
            r"C:\Browser\brave.exe",
            "--incognito",
            "--new-window",
            "http://127.0.0.1:8001",
        ]
    ]


def test_open_url_uses_each_supported_private_flag(monkeypatch):
    from src.runtime import browser

    launched = []
    expected = {
        "msedge": "--inprivate",
        "chrome": "--incognito",
        "firefox": "-private-window",
    }

    monkeypatch.setattr(
        browser.subprocess,
        "Popen",
        lambda command: launched.append(command),
    )

    # Brave is intentionally absent so the remaining browser candidates are
    # exercised in isolation.
    for name, flag in expected.items():
        monkeypatch.setattr(
            browser,
            "_find_executable",
            lambda names, relative_paths, selected=name: (
                rf"C:\Browser\{selected}.exe"
                if selected in names
                else None
            ),
        )
        assert browser.open_url("http://localhost:8001", private=True) is True
        assert launched[-1][1:] == [flag] + (
            [] if name == "firefox" else ["--new-window"]
        ) + ["http://localhost:8001"]


def test_open_url_falls_back_to_system_browser(monkeypatch):
    from src.runtime import browser

    opened = []
    monkeypatch.setattr(browser, "_find_executable", lambda *_args: None)
    monkeypatch.setattr(browser.webbrowser, "open", lambda url: opened.append(url) or True)

    assert browser.open_url("http://localhost:8001", private=True) is True
    assert opened == ["http://localhost:8001"]
