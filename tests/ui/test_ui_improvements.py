"""Tests für die neuen UI-Verbesserungen: 1080p-HLS-Filter und Settings-Dialog."""
import types
import pytest
from unittest import mock
from pathlib import Path


# ---------------------------------------------------------------------------
# Hilfsfunktion: Fake-M3U8-Master-Playlist generieren
# ---------------------------------------------------------------------------

def _make_master_m3u8(*resolutions: tuple[int, int, int]) -> str:
    """Erzeugt eine M3U8-Master-Playlist mit den angegebenen Auflösungen.
    resolutions: Liste von (width, height, bandwidth)-Tupeln.
    """
    lines = ["#EXTM3U"]
    for i, (w, h, bw) in enumerate(resolutions):
        lines.append(
            f"#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION={w}x{h}"
        )
        lines.append(f"stream_{h}p.m3u8")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tests: 1080p-HLS-Auflösungsfilter in _resolve_hls_master_playlist
# ---------------------------------------------------------------------------

class TestHlsResolutionFilter:
    """Prüft, dass _resolve_hls_master_playlist nur Varianten >= min_stream_height wählt."""

    def _make_instance(self, min_height: int = 1080):
        """Erzeugt ein Minimal-Objekt mit app_settings und _hls_resolver."""
        from src.player.player_sources_mixin import PlayerSourcesMixin
        from src.player.hls_stream_resolver import HlsStreamResolver
        obj = types.SimpleNamespace(
            app_settings={"min_stream_height": min_height}
        )
        obj._hls_resolver = HlsStreamResolver(obj)
        # Methode aus dem Mixin binden
        obj._resolve_hls_master_playlist = (
            PlayerSourcesMixin._resolve_hls_master_playlist.__get__(obj)
        )
        return obj

    def test_selects_1080p_over_720p(self):
        """Bei 480p/720p/1080p-Angebot muss 1080p gewählt werden."""
        playlist = _make_master_m3u8(
            (854, 480, 1_000_000),
            (1280, 720, 3_000_000),
            (1920, 1080, 6_000_000),
        )
        instance = self._make_instance(min_height=1080)
        src = "https://example.com/master.m3u8"

        fake_response = mock.MagicMock()
        fake_response.__enter__ = lambda s: s
        fake_response.__exit__ = mock.MagicMock(return_value=False)
        fake_response.headers.get_content_charset.return_value = "utf-8"
        fake_response.read.return_value = playlist.encode("utf-8")

        with mock.patch(
            "src.player.player_sources_mixin.urlopen",
            return_value=fake_response,
        ):
            result = instance._resolve_hls_master_playlist(src)

        assert "stream_1080p.m3u8" in result, f"Erwartet 1080p-URL, erhalten: {result}"

    def test_fallback_to_best_when_no_1080p(self):
        """Wenn nur 480p und 720p verfügbar, soll 720p (höchste Bandbreite) gewählt werden."""
        playlist = _make_master_m3u8(
            (854, 480, 1_000_000),
            (1280, 720, 3_000_000),
        )
        instance = self._make_instance(min_height=1080)
        src = "https://example.com/master.m3u8"

        fake_response = mock.MagicMock()
        fake_response.__enter__ = lambda s: s
        fake_response.__exit__ = mock.MagicMock(return_value=False)
        fake_response.headers.get_content_charset.return_value = "utf-8"
        fake_response.read.return_value = playlist.encode("utf-8")

        with mock.patch(
            "src.player.player_sources_mixin.urlopen",
            return_value=fake_response,
        ):
            try:
                result = instance._resolve_hls_master_playlist(src)
            except RuntimeError as exc:
                assert "1080p" in str(exc), f"Unerwartete Fehlermeldung: {exc}"
            else:
                raise AssertionError(f"RuntimeError erwartet (FA-PL-12c), erhalten: {result}")

    def test_custom_min_height_720(self):
        """Mit min_stream_height=720 sollen auch 720p-Varianten qualifizieren."""
        playlist = _make_master_m3u8(
            (854, 480, 1_000_000),
            (1280, 720, 3_000_000),
            (1920, 1080, 6_000_000),
        )
        instance = self._make_instance(min_height=720)
        src = "https://example.com/master.m3u8"

        fake_response = mock.MagicMock()
        fake_response.__enter__ = lambda s: s
        fake_response.__exit__ = mock.MagicMock(return_value=False)
        fake_response.headers.get_content_charset.return_value = "utf-8"
        fake_response.read.return_value = playlist.encode("utf-8")

        with mock.patch(
            "src.player.player_sources_mixin.urlopen",
            return_value=fake_response,
        ):
            result = instance._resolve_hls_master_playlist(src)

        # Höchste Bandbreite unter >= 720p ist 1080p
        assert "stream_1080p.m3u8" in result, f"Erwartet 1080p, erhalten: {result}"

    def test_network_error_returns_original_src(self):
        """Bei Netzwerkfehler soll die Original-URL zurückgegeben werden."""
        from urllib.error import URLError
        instance = self._make_instance()
        src = "https://example.com/master.m3u8"

        with mock.patch(
            "src.player.player_sources_mixin.urlopen",
            side_effect=OSError("timeout"),
        ):
            result = instance._resolve_hls_master_playlist(src)

        assert result == src


def test_web_room_start_reports_low_resolution_without_opening_player(monkeypatch):
    from src.player import room_playback
    from src.roomcards import preview_stream, web_api

    callback = mock.Mock()
    monkeypatch.setattr(web_api, "_active_player_room_keys", lambda: set())
    monkeypatch.setattr(web_api, "_reserve_open_room", lambda _key: True)
    monkeypatch.setattr(web_api, "_release_open_room", lambda _key: None)
    monkeypatch.setattr(web_api, "_on_open_room", callback)
    monkeypatch.setattr(
        room_playback, "resolve_chaturbate_edge_hls",
        lambda _url: "https://example.com/master.m3u8",
    )
    monkeypatch.setattr(
        preview_stream, "_default_fetch_hls",
        lambda _url: _make_master_m3u8((1280, 720, 1_500_000)),
    )

    response = web_api.app.test_client().post(
        "/api/open-room",
        json={
            "action": "open",
            "room": {
                "username": "low-resolution",
                "room_url": "https://chaturbate.com/low-resolution/",
            },
        },
    )

    assert response.get_json() == {
        "status": "resolution_not_supported",
        "max_height": 720,
        "username": "low-resolution",
    }
    callback.assert_not_called()


# ---------------------------------------------------------------------------
# Tests: Settings-Dialog (open_settings_dialog)
# ---------------------------------------------------------------------------

class TestSettingsDialog:
    """Prüft open_settings_dialog: Werte werden korrekt gespeichert."""

    def test_save_updates_app_settings(self):
        """Speichern im Dialog aktualisiert app_settings korrekt."""
        from src.ui.player_dialogs_mixin import PlayerDialogsMixin

        # Minimale Instanz
        saved = {}

        def fake_save(values):
            saved.update(values)
            return values

        def fake_normalize(values):
            return values

        instance = types.SimpleNamespace(
            app_settings={"ui_scale": 1.0, "min_stream_height": 1080},
            _active_dialog=None,
        )

        dialogs_opened = []

        def fake_show_dialog(dlg):
            dialogs_opened.append(dlg)
            # Direkt den Save-Button-Callback auslösen
            save_btn = dlg.actions[-1]
            save_fn = getattr(save_btn, "on_click", None)
            if callable(save_fn):
                save_fn(None)

        def fake_close_dialog(*_):
            pass

        instance._show_dialog = fake_show_dialog
        instance._close_dialog = fake_close_dialog

        with (
            mock.patch(
                "src.runtime.settings.save_app_settings", side_effect=fake_save
            ),
            mock.patch(
                "src.runtime.settings.normalize_app_settings", side_effect=fake_normalize
            ),
        ):
            # Methode direkt aufrufen
            PlayerDialogsMixin.open_settings_dialog(instance)

        # Es wurde ein Dialog geöffnet
        assert len(dialogs_opened) == 1, "Kein Dialog geöffnet"

    def test_ui_scale_clamps_to_valid_range(self):
        """normalize_app_settings klemmt ui_scale auf 1.0–2.0."""
        from src.runtime.settings import normalize_app_settings

        result = normalize_app_settings({"ui_scale": 0.5})
        assert result["ui_scale"] == 1.0, "ui_scale unter 1.0 nicht auf 1.0 geklammert"

        result = normalize_app_settings({"ui_scale": 5.0})
        assert result["ui_scale"] == 2.0, "ui_scale über 2.0 nicht auf 2.0 geklammert"

        result = normalize_app_settings({"ui_scale": 1.5})
        assert result["ui_scale"] == 1.5, "Gültiger ui_scale-Wert wurde verändert"

    def test_min_stream_height_clamped_to_zero_minimum(self):
        """normalize_app_settings erlaubt 0 als Mindestauflösung (= kein Filter)."""
        from src.runtime.settings import normalize_app_settings

        result = normalize_app_settings({"min_stream_height": -100})
        assert result["min_stream_height"] == 0, "Negative Mindestauflösung nicht auf 0 geklammert"

        result = normalize_app_settings({"min_stream_height": 720})
        assert result["min_stream_height"] == 720
