import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import flet as ft

from ui.window import PlayerWindow

LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s [%(threadName)s]: %(message)s"


def _log_file_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Logs"
    else:
        base = Path(
            os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")
        )
    return base / "Gridplayer" / "gridplayer.log"


def _configure_logging() -> None:
    logging.basicConfig(format=LOG_FORMAT)
    app_logger = logging.getLogger("app")
    app_logger.setLevel(LOG_LEVEL)

    log_path = _log_file_path()
    if any(
        isinstance(handler, RotatingFileHandler)
        and Path(handler.baseFilename) == log_path.resolve()
        for handler in app_logger.handlers
    ):
        return
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_path,
            maxBytes=2_000_000,
            backupCount=3,
            encoding="utf-8",
        )
    except OSError:
        app_logger.warning(
            "Persistent logging unavailable in %s",
            log_path.parent,
            exc_info=True,
        )
        return

    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    app_logger.addHandler(handler)
    app_logger.info("Persistent application log: %s", log_path)


def main(page: ft.Page) -> None:
    _configure_logging()
    PlayerWindow(page)


if __name__ == "__main__":
    ft.run(main)
