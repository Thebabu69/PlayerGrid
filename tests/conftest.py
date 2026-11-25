import importlib
import pytest

# Detect Flask availability without importing it (avoid side-effects)
flask_spec = importlib.util.find_spec("flask")
FLASK_AVAILABLE = flask_spec is not None


@pytest.fixture(autouse=True)
def playergrid_runtime_log_dir(tmp_path, monkeypatch):
    """Route all pytest runtime logs into a per-test temporary directory."""
    log_dir = tmp_path / "playergrid-runtime-logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("PLAYERGRID_LOG_DIR", str(log_dir))
    return log_dir


def pytest_collection_modifyitems(config, items):
    """If Flask isn't available in the environment, skip tests that look like
    they depend on Flask (heuristic: module/file name contains 'headless',
    'roomcards', 'web', or 'dev_server'). This keeps CI from failing when
    optional dev dependencies are not installed.
    """
    if FLASK_AVAILABLE:
        return

    skip_marker = pytest.mark.skip(reason="Flask not installed; skipping Flask-dependent tests")
    skip_keywords = ("headless", "roomcards", "web", "dev_server")

    for item in items:
        nodeid = item.nodeid.lower()
        if any(k in nodeid for k in skip_keywords):
            item.add_marker(skip_marker)
