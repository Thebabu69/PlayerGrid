import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[2]


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_http(url, process, timeout=15):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stderr.read() if process.stderr else ""
            raise AssertionError(
                f"Webserver beendet mit {process.returncode}: {output}"
            )
        try:
            with urlopen(url, timeout=0.5) as response:
                return response.status, response.read()
        except OSError as exc:
            last_error = exc
            time.sleep(0.1)
    raise AssertionError(f"Keine HTTP-Antwort von {url}: {last_error}")


def test_standalone_web_server_serves_page_assets_and_api():
    port = _free_port()
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "src.player",
            "--run-roomcards-web-server",
            "--web-port",
            str(port),
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        status, html = _wait_for_http(f"http://127.0.0.1:{port}/", process)
        assert status == 200
        assert b"<title>Roomcards</title>" in html

        status, javascript = _wait_for_http(
            f"http://127.0.0.1:{port}/static/app.js", process
        )
        assert status == 200
        assert b"setActiveTab" in javascript

        # /api/rooms intentionally is not called here: the real standalone
        # process uses the external Chaturbate API and may legitimately wait
        # for its configured network timeout. Its fake-backed behavior is
        # covered by verify_web_ui.py and test_web_api.py.
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
