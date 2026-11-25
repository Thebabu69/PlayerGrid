"""PlayerGrid Card Builder.

Kapselt die Konstruktion, Zusammensetzung und responsive Skalierung
der Flet-Player-Karten (Video, Controls, Overlays, Gesten).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import flet as ft
import flet_video as fv
from src.runtime.core import append_runtime_log

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet


class PlayerCardBuilder:
    """Baut und skaliert die UI-Karten-Controls für einzelne Video-Player-Slots."""

    def __init__(self, host: PlayerGridFlet) -> None:
        """Initialisiert den Card-Builder mit der Host-Instanz.

        Input:
            host (PlayerGridFlet): Referenz auf die übergeordnete PlayerGrid-Anwendung.
        """
        self.host = host

    def build_player_card(
        self,
        entry_id: int,
        src: str,
        label: str,
        original_src: str | None = None,
        source_type: str | None = None,
        player_state: dict[str, Any] | None = None,
        detail_status: ft.Text | None = None,
        detail_meta: ft.Text | None = None,
        is_live_cache: bool = False,
    ) -> tuple[ft.Container, fv.Video]:
        """Konstruiert das vollständige Flet-UI-Karten-Control für eine Video-Player-Instanz.

        Input:
            entry_id (int): Eindeutige ID des neuen Player-Eintrags.
            src (str): Wiedergabe-URL oder lokaler Dateipfad.
            label (str): Beschriftung des Players (z. B. Raumname oder Dateiname).
            original_src (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            source_type (str | None, optional): Optionaler Quellentyp. Standard ist None.
            player_state (dict[str, Any] | None, optional): Optionaler vorheriger Player-Status. Standard ist None.
            detail_status (ft.Text | None, optional): Text-Control für den Status. Standard ist None.
            detail_meta (ft.Text | None, optional): Text-Control für Metadaten. Standard ist None.
            is_live_cache (bool, optional): Kennzeichnet Live-Cache-Wiedergabe. Standard ist False.

        Was passiert:
            1. Initialisiert den Player-Zustand und erstellt das flet_video.Video Control.
            2. Erzeugt Status-Overlays, obere Menüleiste (Favorit, Fenster, Download, Optionen, Schließen).
            3. Erstellt die untere Steuerleiste mit Play/Pause, Mute, Lautstärkeregler, Zeitanzeige, Tempo und Vollbild.
            4. Baut den Stack aus Video-, Gesten- und Overlay-Layern zusammen und verpackt ihn in eine Responsive-Karte.

        Output:
            tuple[ft.Container, fv.Video]: Tupel aus dem fertigen Karten-Container und dem Video-Control.
        """
        host = self.host
        initial_state = host._new_player_state(player_state)
        detail_status = detail_status or ft.Text(
            "",
            size=11,
            color=ft.Colors.OUTLINE,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        detail_meta = detail_meta or ft.Text(
            "",
            size=10,
            color=ft.Colors.OUTLINE,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        try:
            initial_playlist = [fv.VideoMedia(src)]
            # MPV Engine Tuning: Hardware-Beschleunigung und elastischer Puffer
            video_config = fv.VideoConfiguration(
                mpv_properties={
                    "video-sync": "audio",
                    "autosync": "30",
                    "audio-pitch-correction": "yes",
                    "demuxer-max-bytes": "16MiB",
                    "demuxer-readahead-secs": 4,
                    "keep-open": "always",
                    "keep-open-pause": "no",
                }
            )
            video = fv.Video(
                key=f"player-video-{entry_id}",
                expand=True,
                autoplay=bool(initial_state["playing"]),
                pause_upon_entering_background_mode=False,
                playlist=initial_playlist,
                configuration=video_config,
                aspect_ratio=16 / 9,
                volume=initial_state["volume"],
                muted=bool(initial_state["muted"]),
                on_load=lambda _e, eid=entry_id: host._on_player_video_ready(eid),
                on_complete=lambda _e, eid=entry_id: host._on_player_video_complete(eid),
                on_duration_change=lambda e, eid=entry_id: host._on_player_video_duration_change(
                    eid, 
                    e.data if hasattr(e, "data") and e.data is not None else "0"
                ),
                on_position_change=lambda e, eid=entry_id: host._on_player_video_position_change(
                    eid, 
                    e.data if hasattr(e, "data") and e.data is not None else "0"
                ),
            )
        except Exception as exc:
            try:
                if callable(append_runtime_log):
                    append_runtime_log(
                        "player_build_card",
                        "video-create-error",
                        src=src,
                        entry_id=entry_id,
                        error=str(exc),
                    )
            except Exception:
                pass
            raise

        status_overlay_text = ft.Text(
            "Pausiert" if initial_state["playing"] is False else "",
            size=18,
            weight=ft.FontWeight.W_700,
            color=ft.Colors.WHITE,
            text_align=ft.TextAlign.CENTER,
        )
        status_overlay = ft.Container(
            visible=bool(initial_state["playing"] is False),
            alignment=ft.Alignment(0, 0),
            bgcolor=ft.Colors.with_opacity(0.62, ft.Colors.BLUE_GREY_900),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            content=status_overlay_text,
            on_hover=lambda event, eid=entry_id: host._on_player_card_hover(event, eid),
            on_click=lambda _e, eid=entry_id: host._toggle_player_play_pause(eid),
        )
        action_buttons = []
        download_src = original_src or src
        keep_btn = None
        download_btn = None
        favorite_btn = None
        more_actions_btn = None
        if not host.player_only_mode:

            favorite_key = host._player_favorite_key(download_src)
            if favorite_key:
                favorites = list(host.app_settings.get("roomcard_favorites", []) or [])
                is_favorite = favorite_key in favorites
                favorite_btn = host._player_action_button(
                    ft.Icons.STAR if is_favorite else ft.Icons.STAR_BORDER,
                    (
                        "Favorit entfernen"
                        if is_favorite
                        else "Als Favorit markieren"
                    ),
                    lambda _e, source=download_src: host._toggle_player_favorite(
                        source
                    ),
                    icon_size=24,
                )
                favorite_btn.icon_color = ft.Colors.AMBER if is_favorite else ft.Colors.WHITE
                action_buttons.append(favorite_btn)

            is_local_source = download_src.startswith("file:///")
            is_playback_only = (
                not is_local_source
            ) and host._is_playback_only_source(download_src)
            is_web_source = download_src.startswith(
                "http://"
            ) or download_src.startswith("https://")
            show_record_controls = is_web_source and not is_playback_only

            if show_record_controls:
                keep_btn = host._player_action_button(
                    ft.Icons.SAVE_ALT,
                    "Aufnahme am Ende behalten",
                    lambda _e, eid=entry_id: host.keep_auto_recording_now(eid),
                )
                keep_btn.height = 26
                keep_btn.width = 26
                keep_btn.visible = False
                action_buttons.append(keep_btn)

            if show_record_controls:
                download_btn = host._player_action_button(
                    ft.Icons.DOWNLOAD,
                    "Download starten",
                    lambda _e, source=download_src: host.start_download_for_source(
                        source
                    ),
                )
                download_btn.height = 26
                download_btn.width = 26
                action_buttons.append(download_btn)
            more_actions_btn = ft.PopupMenuButton(
                tooltip="Weitere Aktionen",
                menu_position=ft.PopupMenuPosition.UNDER,
            )
            more_actions_btn.icon = ft.Icons.MORE_VERT
            more_actions_btn.items = host._build_player_action_menu_items(
                entry_id, source=src, original_src=original_src
            )
            more_actions_btn.style = ft.ButtonStyle(
                padding=0,
                bgcolor=ft.Colors.with_opacity(0.45, ft.Colors.BLACK),
                shape=ft.RoundedRectangleBorder(radius=999),
            )
            action_buttons.append(more_actions_btn)
            action_buttons.append(
                host._player_action_button(
                    ft.Icons.CLOSE,
                    "Video schließen",
                    lambda _e, eid=entry_id: host.remove_source(eid),
                )
            )
        raw_volume_slider = ft.Slider(
            min=0,
            max=100,
            value=initial_state["volume"],
            width=120,
            height=16,
            active_color=ft.Colors.LIGHT_BLUE_400,
            inactive_color=ft.Colors.with_opacity(0.3, ft.Colors.WHITE),
            on_change_end=lambda e, eid=entry_id: host._on_volume_slider_change(
                eid, e.control.value
            ),
        )
        volume_slider = ft.Container(
            width=120,
            theme=ft.Theme(
                slider_theme=ft.SliderTheme(
                    track_height=3,
                    thumb_size=ft.Size.square(9),
                    overlay_color=ft.Colors.TRANSPARENT,
                )
            ),
            content=raw_volume_slider,
        )
        volume_slider.raw_slider = raw_volume_slider  # type: ignore[attr-defined]
        mute_btn = ft.IconButton(
            tooltip="Stumm umschalten (Alt + Klick für Audio-Solo)",
            width=22,
            height=22,
        )
        mute_btn.icon = (
            ft.Icons.VOLUME_OFF
            if initial_state["muted"]
            else ft.Icons.VOLUME_UP
        )
        mute_btn.icon_size = 14
        mute_btn.padding = 0
        def _handle_mute_click(e, eid=entry_id):
            """Schaltet Audio-Solo bei Alt-Klick oder wechselt Stummschaltung."""
            if getattr(e, "alt", False) is True:
                getattr(host, "_audio_solo_player", host._toggle_player_mute)(eid)
            else:
                host._toggle_player_mute(eid)
        mute_btn.on_click = _handle_mute_click

        play_pause_btn = ft.IconButton(
            tooltip="Pause" if initial_state.get("playing", True) else "Abspielen",
            width=22,
            height=22,
        )
        play_pause_btn.icon = (
            ft.Icons.PAUSE_ROUNDED
            if initial_state.get("playing", True)
            else ft.Icons.PLAY_ARROW_ROUNDED
        )
        play_pause_btn.icon_size = 14
        play_pause_btn.padding = 0
        play_pause_btn.on_click = lambda _e, eid=entry_id: host._toggle_player_play_pause(eid)

        curr_speed = float(initial_state.get("playback_rate", 1.0) or 1.0)
        speed_text = ft.Text(f"{curr_speed:g}x", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        speed_badge = ft.Container(
            visible=True,
            padding=ft.Padding.symmetric(horizontal=5, vertical=2),
            border_radius=4,
            bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.BLUE_GREY_700),
            content=speed_text,
            tooltip="Tempo umschalten (1.0x -> 1.25x -> 1.5x -> 2.0x -> 0.5x)",
            on_click=lambda _e, eid=entry_id: host._cycle_player_speed(eid),
        )

        options_items: list[ft.PopupMenuItem] = []
        if not str(src).startswith(("http://", "https://")) and Path(str(src)).is_file():
            options_items.append(
                ft.PopupMenuItem(
                    content=ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.CONTENT_CUT, size=15, color=ft.Colors.AMBER_400),
                            ft.Text("Video manuell trimmen"),
                        ],
                    ),
                    on_click=lambda _e, s=src, eid=entry_id: getattr(host, "open_manual_trim_dialog", lambda *a: None)(s, eid),
                )
            )

        entry_data = host._find_entry(entry_id) if hasattr(host, "_find_entry") else None
        live_dot = ft.Container(width=6, height=6, border_radius=3, bgcolor=ft.Colors.RED_400)
        live_text = ft.Text("LIVE", size=9, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
        live_btn = ft.Container(
            visible=bool(is_live_cache or str(src).startswith(("http://", "https://")) or (entry_data and entry_data.get("is_live"))),
            padding=ft.Padding.symmetric(horizontal=4, vertical=1),
            border_radius=3,
            bgcolor=ft.Colors.with_opacity(0.4, ft.Colors.RED_900),
            tooltip="Zum Live-Ende springen",
            on_click=lambda _e, eid=entry_id: host._jump_player_to_live(eid),
            content=ft.Row(
                spacing=3,
                tight=True,
                controls=[
                    live_dot,
                    live_text,
                ],
            ),
        )

        options_btn = ft.PopupMenuButton(
            tooltip="Optionen / Werkzeuge",
            visible=len(options_items) > 0,
        )
        options_btn.content = ft.Container(
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
            border_radius=4,
            bgcolor=ft.Colors.with_opacity(0.5, ft.Colors.BLACK),
            content=ft.Icon(ft.Icons.SETTINGS, size=13, color=ft.Colors.WHITE),
        )
        options_btn.items = options_items

        # Medienart-Badge oben links (Aufnahme / Stream / Datei)
        is_rec = bool(entry_data and (entry_data.get("auto_record") or entry_data.get("active_download_id")))
        if is_rec:
            badge_text = "AUFNAHME"
            badge_color = ft.Colors.RED_400
            badge_bg = ft.Colors.with_opacity(0.35, ft.Colors.RED_900)
        elif bool(str(src).startswith(("http://", "https://"))):
            badge_text = "STREAM"
            badge_color = ft.Colors.LIGHT_BLUE_300
            badge_bg = ft.Colors.with_opacity(0.35, "#0369A1")
        else:
            badge_text = "DATEI"
            badge_color = ft.Colors.GREEN_400
            badge_bg = ft.Colors.with_opacity(0.35, "#065F46")

        media_type_dot = ft.Container(width=5, height=5, border_radius=999, bgcolor=badge_color)
        media_type_text = ft.Text(badge_text, size=8.5, weight=ft.FontWeight.BOLD, color=badge_color)
        media_type_badge = ft.Container(
            padding=ft.Padding.symmetric(horizontal=4, vertical=1),
            border_radius=3,
            bgcolor=badge_bg,
            content=ft.Row(
                spacing=3,
                tight=True,
                controls=[
                    media_type_dot,
                    media_type_text,
                ],
            ),
        )

        # Visueller Audio-Indikator im Header (Grün wenn Ton aktiv, Klick schaltet Audio-Solo)
        is_audio_active = (not bool(initial_state.get("muted", True))) and float(initial_state.get("volume", 0) or 0) > 0
        audio_indicator_icon = ft.Icon(
            icon=ft.Icons.VOLUME_UP if is_audio_active else ft.Icons.VOLUME_OFF,
            size=14,
            color=ft.Colors.GREEN_400 if is_audio_active else ft.Colors.with_opacity(0.35, ft.Colors.WHITE),
        )
        audio_indicator_badge = ft.Container(
            content=audio_indicator_icon,
            padding=ft.Padding.symmetric(horizontal=3, vertical=1),
            border_radius=3,
            bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.GREEN_900) if is_audio_active else ft.Colors.TRANSPARENT,
            tooltip="Ton aktiv • Klick für Audio-Solo (nur diese Kachel hören)" if is_audio_active else "Stumm • Klick für Audio-Solo",
            on_click=lambda _e, eid=entry_id: getattr(host, "_audio_solo_player", host._toggle_player_mute)(eid),
        )

        # Visueller Stream-Health-Indikator im Header (Grün = aktiv/fließt, Gelb = Pufferung, Rot = Stall/Unterbrochen)
        health_indicator_dot = ft.Container(
            width=6,
            height=6,
            border_radius=999,
            bgcolor=ft.Colors.GREEN_400,
        )
        health_indicator_badge = ft.Container(
            content=health_indicator_dot,
            padding=ft.Padding.symmetric(horizontal=3, vertical=2),
            border_radius=3,
            bgcolor=ft.Colors.with_opacity(0.2, ft.Colors.BLACK),
            tooltip="Stream-Zustand: Signal stabil (Daten fließen)",
            on_click=lambda _e, eid=entry_id: getattr(host, "_reload_player_source", lambda *a: None)(eid),
        )

        top_overlay = ft.Container(
            top=0,
            left=0,
            right=0,
            visible=True,
            gradient=ft.LinearGradient(
                begin=ft.alignment.Alignment.TOP_CENTER,
                end=ft.alignment.Alignment.BOTTOM_CENTER,
                colors=[
                    ft.Colors.with_opacity(0.88, "#0F172A"),
                    ft.Colors.with_opacity(0.40, "#0F172A"),
                    ft.Colors.TRANSPARENT,
                ],
            ),
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        expand=True,
                        content=ft.Row(
                            spacing=6,
                            tight=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                media_type_badge,
                                health_indicator_badge,
                                audio_indicator_badge,
                                ft.Container(
                                    expand=True,
                                    content=ft.Text(
                                        label,
                                        size=11,
                                        weight=ft.FontWeight.W_600,
                                        color=ft.Colors.WHITE,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                ),
                            ],
                        ),
                    ),
                    ft.Row(spacing=2, tight=True, controls=action_buttons),
                ],
            ),
        )

        progress_slider = ft.Slider(
            min=0,
            max=100,
            value=0,
            height=6,
            expand=True,
            active_color="#38BDF8",
            inactive_color=ft.Colors.with_opacity(0.2, ft.Colors.WHITE),
            thumb_color="#38BDF8",
            on_change_start=lambda _e, eid=entry_id: host._on_progress_slider_change_start(eid),
            on_change=lambda e, eid=entry_id: host._on_progress_slider_change(eid, e.control.value),
            on_change_end=lambda e, eid=entry_id: host._on_progress_slider_seek(
                eid, e.control.value
            ),
        )

        time_text = ft.Text(
            "LIVE",
            size=10,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.RED_400,
        )

        window = getattr(host.page, "window", None)
        is_curr_fs = (
            getattr(window, "full_screen", None) is True
            or getattr(window, "fullscreen", None) is True
        )
        fullscreen_btn = ft.Container(
            padding=ft.Padding.symmetric(horizontal=6, vertical=3),
            border_radius=4,
            bgcolor=ft.Colors.with_opacity(0.5, ft.Colors.BLACK),
            on_click=lambda _e, eid=entry_id: host._toggle_window_fullscreen(eid),
            tooltip="Vollbild umschalten (F11)",
            content=ft.Icon(
                ft.Icons.FULLSCREEN_EXIT if is_curr_fs else ft.Icons.FULLSCREEN,
                size=16,
                color=ft.Colors.WHITE,
            ),
        )

        controls_row = ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                play_pause_btn,
                mute_btn,
                volume_slider,
                time_text,
                live_btn,
                ft.Container(expand=True),
                options_btn,
                fullscreen_btn,
            ],
        )

        bottom_overlay = ft.Container(
            bottom=0,
            left=0,
            right=0,
            visible=True,
            gradient=ft.LinearGradient(
                begin=ft.alignment.Alignment.BOTTOM_CENTER,
                end=ft.alignment.Alignment.TOP_CENTER,
                colors=[
                    ft.Colors.with_opacity(0.92, "#0F172A"),
                    ft.Colors.with_opacity(0.55, "#0F172A"),
                    ft.Colors.TRANSPARENT,
                ],
            ),
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
            theme=ft.Theme(
                slider_theme=ft.SliderTheme(
                    track_height=3,
                    thumb_size=ft.Size.square(9),
                    overlay_color=ft.Colors.TRANSPARENT,
                )
            ),
            content=ft.Column(
                spacing=2,
                tight=True,
                controls=[
                    progress_slider,
                    controls_row,
                ],
            ),
        )

        top_overlay.on_hover = lambda event, eid=entry_id: host._on_player_card_hover(event, eid)
        bottom_overlay.on_hover = lambda event, eid=entry_id: host._on_player_card_hover(event, eid)
        hover_layer = ft.GestureDetector(
            top=0,
            bottom=0,
            left=0,
            right=0,
            on_tap=lambda _e, eid=entry_id: host._toggle_player_play_pause(eid),
            on_double_tap=lambda _e, eid=entry_id: host._toggle_window_fullscreen(eid),
            on_scroll=lambda event, eid=entry_id: host._on_player_card_scroll(event, eid),
            content=ft.Container(
                on_hover=lambda event, eid=entry_id: host._on_player_card_hover(event, eid),
            ),
        )

        video_stack = ft.Stack(
            controls=[
                video,
                hover_layer,
                status_overlay,
                top_overlay,
                bottom_overlay,
            ]
        )

        initial_border_color = "#10B981" if is_audio_active else "#334155"
        card = ft.Container(
            key=f"player-card-{entry_id}",
            bgcolor=ft.Colors.BLACK if host.player_only_mode else "#1E293B",
            border=None if host.player_only_mode else ft.Border.all(2, initial_border_color),
            border_radius=0 if host.player_only_mode else 8,
            padding=0,
            on_hover=lambda event, eid=entry_id: host._on_player_card_hover(event, eid),
            content=ft.Container(
                content=video_stack,
                aspect_ratio=16 / 9,
                expand=True,
            ),
        )

        card.player_status_overlay = status_overlay  # type: ignore[attr-defined]
        card.player_status_overlay_text = status_overlay_text  # type: ignore[attr-defined]
        card.player_top_overlay = top_overlay  # type: ignore[attr-defined]
        card.player_bottom_overlay = bottom_overlay  # type: ignore[attr-defined]
        card.player_progress_slider = progress_slider  # type: ignore[attr-defined]
        card.player_time_text = time_text  # type: ignore[attr-defined]
        card.player_record_toggle_button = keep_btn  # type: ignore[attr-defined]
        card.player_download_button = download_btn  # type: ignore[attr-defined]
        card.player_favorite_button = favorite_btn  # type: ignore[attr-defined]
        card.player_mute_button = mute_btn  # type: ignore[attr-defined]
        card.player_play_pause_button = play_pause_btn  # type: ignore[attr-defined]
        card.player_volume_slider = volume_slider  # type: ignore[attr-defined]
        card.player_fullscreen_button = fullscreen_btn  # type: ignore[attr-defined]
        card.player_live_button = live_btn  # type: ignore[attr-defined]
        card.player_live_dot = live_dot  # type: ignore[attr-defined]
        card.player_live_text = live_text  # type: ignore[attr-defined]
        card.player_is_live_cache = bool(is_live_cache)  # type: ignore[attr-defined]
        card.player_options_button = options_btn  # type: ignore[attr-defined]
        card.player_more_actions_button = more_actions_btn  # type: ignore[attr-defined]
        card.player_speed_badge = speed_badge  # type: ignore[attr-defined]
        card.player_speed_text = speed_text  # type: ignore[attr-defined]
        card.player_media_type_badge = media_type_badge  # type: ignore[attr-defined]
        card.player_media_type_text = media_type_text  # type: ignore[attr-defined]
        card.player_media_type_dot = media_type_dot  # type: ignore[attr-defined]
        card.player_audio_indicator_badge = audio_indicator_badge  # type: ignore[attr-defined]
        card.player_audio_indicator_icon = audio_indicator_icon  # type: ignore[attr-defined]
        card.player_health_indicator_badge = health_indicator_badge  # type: ignore[attr-defined]
        card.player_health_indicator_dot = health_indicator_dot  # type: ignore[attr-defined]

        init_width = getattr(host, "_grid_card_width", lambda: 360.0)() or 360.0
        self.scale_card_controls(card, init_width)
        return card, video

    def scale_card_controls(self, card: ft.Container, tile_width: float) -> None:
        """Skaliert Steuerleisten-Buttons, SliderTheme und Reglerknöpfe responsiv zur Kachelbreite.

        Input:
            card (ft.Container): Kachel-Container des Players.
            tile_width (float): Aktuelle oder berechnete Breite der Kachel in Pixeln.

        Was passiert:
            1. Berechnet den Skalierungsfaktor scale = min(1.45, max(0.72, tile_width / 360.0)).
            2. Erstellt ein passendes ft.SliderTheme mit skaliertem thumb_size und track_height.
            3. Hält volume_slider.width konstant auf 120 Pixel und skaliert die Höhe.
            4. Passt Button-Größen (IconButtons, Speed-Badge, Vollbild) und Textgrößen proportional an.

        Output:
            None: Modifiziert die Control-Eigenschaften der Kachel direkt im UI-Graph.
        """
        if not card:
            return
        w = max(200.0, float(tile_width or 360.0))
        scale = min(1.45, max(0.72, w / 360.0))

        # 1. SliderTheme für Kachel anpassen (Reglerknopf und Track-Höhe)
        bottom_overlay = getattr(card, "player_bottom_overlay", None)
        if bottom_overlay is not None:
            bottom_overlay.theme = ft.Theme(
                slider_theme=ft.SliderTheme(
                    track_height=max(2.5, 3.5 * scale),
                    thumb_size=ft.Size.square(max(7.0, 9.0 * scale)),
                    overlay_color=ft.Colors.TRANSPARENT,
                )
            )

        # 2. Volume Slider: proportionale Breite, SliderTheme synchronisieren
        vol_slider = getattr(card, "player_volume_slider", None)
        if vol_slider is not None:
            vol_slider.width = max(52.0, 84.0 * scale)
            vol_slider.height = max(18.0, 22.0 * scale)
            vol_theme = getattr(vol_slider, "theme", None)
            if vol_theme is not None and getattr(vol_theme, "slider_theme", None) is not None:
                vol_theme.slider_theme.thumb_size = ft.Size.square(max(7.0, 9.0 * scale))
                vol_theme.slider_theme.track_height = max(2.5, 3.5 * scale)

        # 3. Progress Slider (Timeline): Höhe skaliert
        prog_slider = getattr(card, "player_progress_slider", None)
        if prog_slider is not None:
            prog_slider.height = max(8.0, 12.0 * scale)

        # 4. IconButtons: Play/Pause und Mute
        btn_size = max(18.0, 22.0 * scale)
        icon_size = max(11.0, 14.0 * scale)
        for btn in (
            getattr(card, "player_play_pause_button", None),
            getattr(card, "player_mute_button", None),
            getattr(card, "player_fullscreen_button", None),
            getattr(card, "player_live_button", None),
            getattr(card, "player_options_button", None),
        ):
            if btn is not None:
                btn.width = btn_size
                btn.height = btn_size
                btn.icon_size = icon_size

        # 5. Textgrößen: Zeit- und Tempotext
        time_text = getattr(card, "player_time_text", None)
        if time_text is not None:
            time_text.size = max(8.5, 10.5 * scale)

        speed_text = getattr(card, "player_speed_text", None)
        if speed_text is not None:
            speed_text.size = max(8.5, 10.5 * scale)
