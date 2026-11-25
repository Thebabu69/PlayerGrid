# Roomcards UI – Änderungsplan

---

## Übersicht der Änderungen

| # | Datei | Bereich | Änderung |
|---|-------|---------|----------|
| 1 | browser.py | `__init__` Z. 82–93 | Suchfelder kompakt |
| 2 | browser.py | `__init__` Z. 100–106 | Checkboxen → Chips |
| 3 | browser.py | `__init__` Z. 120–136 | Dropdowns kompakter |
| 4 | browser.py | `_build_content()` Z. 186–232 | Layout umbauen |
| 5 | browser.py | `_build_tabs_row()` Z. 156–184 | Tabs als Underline |
| 6 | browser_render.py | `_create_roomcard_entry()` Z. 134–226 | Card kompakter |

---

## 1. `browser.py` — Suchfelder kompakt (Z. 82–93)

**Suchen:**
```python
self.keywords_input = ft.TextField(
    label="Suchbegriffe",
    hint_text="z. B. oil show, yoga, lush",
    expand=True,
    on_change=self._on_keywords_input_change,
)
self.extra_tags_input = ft.TextField(
    label="Weitere Tags",
    hint_text="kommagetrennt",
    width=220,
    on_change=self._on_extra_tags_input_change,
)
```

**Ersetzen durch:**
```python
self.keywords_input = ft.TextField(
    hint_text="Stichwörter...",
    prefix=ft.Text("Suche", size=9, color=ft.Colors.OUTLINE),
    dense=True,
    height=28,
    text_size=10,
    content_padding=ft.Padding(6, 0, 6, 0),
    expand=True,
    on_change=self._on_keywords_input_change,
)
self.extra_tags_input = ft.TextField(
    hint_text="kommagetrennt...",
    prefix=ft.Text("Tags", size=9, color=ft.Colors.OUTLINE),
    dense=True,
    height=28,
    text_size=10,
    content_padding=ft.Padding(6, 0, 6, 0),
    width=200,
    on_change=self._on_extra_tags_input_change,
)
```

---

## 2. `browser.py` — Checkboxen → Chips (Z. 100–106)

**Suchen:**
```python
self.tag_checks = {
    tag: ft.Checkbox(
        label=f"#{tag}", value=False, width=ROOMCARD_TAG_ITEM_WIDTH,
        on_change=lambda e, t=tag: self._on_tag_check_change(t, bool(e.control.value)),
    )
    for tag in ROOMCARD_TAG_OPTIONS
}
```

**Ersetzen durch:**
```python
self._tag_chip_states: dict[str, bool] = {tag: False for tag in ROOMCARD_TAG_OPTIONS}
self._tag_chip_controls: dict[str, ft.Container] = {}

def _make_chip(tag: str) -> ft.Container:
    chip = ft.Container(
        content=ft.Text(f"#{tag}", size=9, color=ft.Colors.OUTLINE),
        padding=ft.Padding(6, 2, 6, 2),
        border_radius=20,
        border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
        bgcolor=ft.Colors.SURFACE_CONTAINER,
        on_click=lambda e, t=tag: self._on_chip_click(t),
    )
    self._tag_chip_controls[tag] = chip
    return chip

self.tag_checks = {tag: _make_chip(tag) for tag in ROOMCARD_TAG_OPTIONS}
```

**Neue Methode hinzufügen (nach `__init__`):**
```python
def _on_chip_click(self, tag: str) -> None:
    self._tag_chip_states[tag] = not self._tag_chip_states.get(tag, False)
    chip = self._tag_chip_controls.get(tag)
    if chip:
        active = self._tag_chip_states[tag]
        chip.border = ft.border.all(1, ft.Colors.PRIMARY if active else ft.Colors.OUTLINE_VARIANT)
        chip.bgcolor = ft.Colors.PRIMARY_CONTAINER if active else ft.Colors.SURFACE_CONTAINER
        if isinstance(chip.content, ft.Text):
            chip.content.color = ft.Colors.ON_PRIMARY_CONTAINER if active else ft.Colors.OUTLINE
        self.page.update()
    self._on_tag_check_change(tag, self._tag_chip_states[tag])
```

**Hinweis:** Überall wo `e.control.value` von `tag_checks[tag]` gelesen wird (z.B. `_get_selected_tags()`), muss auf `self._tag_chip_states.get(tag, False)` umgestellt werden. Suche nach `tag_checks` in allen Mixin-Dateien.

---

## 3. `browser.py` — Dropdowns kompakter (Z. 120–136)

**Suchen:**
```python
self.fetch_limit_dropdown = ft.Dropdown(
    options=[ft.dropdown.Option(text=label, key=str(count)) for label, count in ROOMCARD_FETCH_LIMIT_OPTIONS],
    value=str(self.roomcard_fetch_limit),
    on_select=self.on_fetch_limit_change,
)
self.refresh_interval_dropdown = ft.Dropdown(
    width=110, dense=True,
    ...
)
self.tag_match_mode_dropdown = ft.Dropdown(
    width=220, dense=True,
    ...
)
```

**Ersetzen durch** (alle drei Dropdowns `dense=True`, schmaler):
```python
self.fetch_limit_dropdown = ft.Dropdown(
    options=[ft.dropdown.Option(text=label, key=str(count)) for label, count in ROOMCARD_FETCH_LIMIT_OPTIONS],
    value=str(self.roomcard_fetch_limit),
    dense=True,
    width=70,
    text_size=10,
    on_select=self.on_fetch_limit_change,
)
self.refresh_interval_dropdown = ft.Dropdown(
    dense=True,
    width=70,
    text_size=10,
    value=str(self.roomcard_refresh_interval_seconds),
    options=[ft.dropdown.Option(str(s), label) for label, s in ROOMCARD_REFRESH_INTERVAL_OPTIONS],
    on_select=self.on_refresh_interval_change,
)
self.tag_match_mode_dropdown = ft.Dropdown(
    dense=True,
    width=70,
    text_size=10,
    value=self.tag_match_mode,
    options=[ft.dropdown.Option(v, label) for v, label in ROOMCARD_TAG_MATCH_MODE_OPTIONS],
    on_select=self.on_tag_match_mode_change,
)
```

---

## 4. `browser.py` — `_build_content()` umbauen (Z. 186–232)

**Suchen (gesamte Methode Z. 186–232):**
```python
def _build_content(self) -> ft.Control:
    top_actions = [
        ft.FilledTonalButton("Suchen", ...),
        ft.TextButton("Bilder aktualisieren", ...),
        ...
    ]
    ...
    return ft.Column(...)
```

**Ersetzen durch:**
```python
def _build_content(self) -> ft.Control:
    # Ansicht-Menü
    ansicht_items = [
        ft.PopupMenuItem(text="Bilder aktualisieren", on_click=self.refresh_roomcard_images),
        ft.PopupMenuItem(text="Filter leeren", on_click=self.reset_filters),
        ft.PopupMenuItem(text="Suchen", on_click=self.show_roomcards_results),
    ]
    ansicht_btn = ft.PopupMenuButton(
        content=ft.Container(
            content=ft.Row([ft.Text("Ansicht", size=10), ft.Text("▾", size=9, color=ft.Colors.OUTLINE)], spacing=2),
            padding=ft.Padding(6, 3, 6, 3),
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=3,
        ),
        items=ansicht_items,
    )

    # Einstellungen-Menü
    einstellungen_items = []
    if self.on_open_room is None:
        einstellungen_items += [
            ft.PopupMenuItem(text="Haupt-App öffnen", on_click=self._open_main_app_with_roomcards),
            ft.PopupMenuItem(text="Player öffnen", on_click=self._open_empty_player_grid),
            ft.PopupMenuItem(text="Downloadpfad wählen", on_click=self._choose_download_directory),
            ft.PopupMenuItem(text="Downloadordner öffnen", on_click=self._open_download_folder),
        ]
    einstellungen_btn = ft.PopupMenuButton(
        content=ft.Container(
            content=ft.Row([ft.Text("Einstellungen", size=10), ft.Text("▾", size=9, color=ft.Colors.OUTLINE)], spacing=2),
            padding=ft.Padding(6, 3, 6, 3),
            border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=3,
        ),
        items=einstellungen_items if einstellungen_items else [ft.PopupMenuItem(text="(keine)")],
    )

    # Menüleiste
    menubar = ft.Row(
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ansicht_btn,
            einstellungen_btn,
            ft.VerticalDivider(width=1, color=ft.Colors.OUTLINE_VARIANT),
            ft.Text("Tag-Modus", size=9, color=ft.Colors.OUTLINE),
            self.tag_match_mode_dropdown,
            ft.Text("Bild", size=9, color=ft.Colors.OUTLINE),
            self.refresh_interval_dropdown,
            ft.Text("Limit", size=9, color=ft.Colors.OUTLINE),
            self.fetch_limit_dropdown,
            ft.Text("", expand=True),
            self.status,
        ],
    )

    # Suchzeile
    search_row = ft.Row(
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            self.keywords_input,
            self.extra_tags_input,
            self.similar_rooms_back_button,
        ],
    )

    # Chip-Zeile (wrapping)
    chips_row = ft.Row(
        wrap=True,
        spacing=4,
        run_spacing=4,
        controls=list(self.tag_checks.values()),
    )

    return ft.Column(
        expand=True,
        spacing=4,
        controls=[
            menubar,
            search_row,
            chips_row,
            self._build_tabs_row(),
            self.download_dir_text,
            self.cards_grid,
        ],
    )
```

---

## 5. `browser.py` — Tabs als Underline (Z. 156–184)

**Suchen:** gesamte `_build_tabs_row()`-Methode

**Ersetzen durch:**
```python
def _build_tabs_row(self) -> ft.Row:
    def make_tab_button(key: str, label: str) -> ft.Container:
        is_active = self.roomcard_tab == key

        def on_click(_e, tab_key=key):
            self.roomcard_tab = tab_key
            for k, btn in self.roomcard_tab_buttons.items():
                btn.border = ft.Border(bottom=ft.BorderSide(2, ft.Colors.PRIMARY)) if k == tab_key else None
                if isinstance(btn.content, ft.Text):
                    btn.content.color = ft.Colors.ON_SURFACE if k == tab_key else ft.Colors.ON_SURFACE_VARIANT
            if self._last_room_payload is not None:
                self._apply_room_payload(self._last_room_payload)
            else:
                self.load_roomcards()

        tab = ft.Container(
            content=ft.Text(
                label, size=10,
                color=ft.Colors.ON_SURFACE if is_active else ft.Colors.ON_SURFACE_VARIANT,
            ),
            padding=ft.Padding(8, 4, 8, 4),
            border=ft.Border(bottom=ft.BorderSide(2, ft.Colors.PRIMARY)) if is_active else None,
            on_click=on_click,
        )
        self.roomcard_tab_buttons[key] = tab
        return tab

    tabs = [make_tab_button(key, label) for key, label in ROOMCARD_TAB_OPTIONS]
    row = ft.Row(spacing=0, controls=tabs)
    self.roomcard_tabs_row = row
    return row
```

---

## 6. `browser_render.py` — Card kompakter (Z. 134–226)

**Suchen:** gesamten `_create_roomcard_entry()`-Inhalt ab `card = ft.Container(...)` (Z. 159)

**Ersetzen durch:**
```python
key = self._room_key(room)
border = ft.border.all(2, ft.Colors.GREEN_400) if (active_keys and key in active_keys) else None
is_favorite = key in getattr(self, "favorite_rooms", [])

image = ft.Image(
    src=self._build_image_src(room.get("img")),
    fit=ft.BoxFit.COVER,
    error_content=ft.Container(
        alignment=ft.Alignment(0, 0),
        content=ft.Text("Kein Bild", size=9, color=ft.Colors.OUTLINE),
    ),
)

# Stern-Icon für Favorit (Overlay oben rechts)
fav_star = ft.Text(
    "★",
    size=14,
    color=ft.Colors.YELLOW_400 if is_favorite else ft.Colors.with_opacity(0.25, ft.Colors.WHITE),
)
fav_overlay = ft.Container(
    content=fav_star,
    right=4, top=4,
    on_click=lambda _e, r=room: self._toggle_favorite_room(r),
)

image_stack = ft.Stack(
    controls=[
        ft.Container(
            height=ROOMCARD_IMAGE_HEIGHT,
            border_radius=6,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            bgcolor=ft.Colors.BLACK,
            content=image,
        ),
        fav_overlay,
    ],
)

card = ft.Container(
    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
    border_radius=6,
    border=border,
    padding=ft.Padding(6, 6, 6, 6),
    on_hover=lambda e, r=room: self._on_card_hover(e, r),
    content=ft.Column(
        spacing=4,
        controls=[
            image_stack,
            ft.Text(username, weight=ft.FontWeight.W_600, size=11,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Text(" · ".join(header_parts), size=9, color=ft.Colors.OUTLINE,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Text(subject or "", size=9, color=ft.Colors.OUTLINE,
                    max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Text(
                " ".join(f"#{t}" for t in tags) if tags else "",
                size=8, color=ft.Colors.BLUE_200,
                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.Row(
                spacing=3,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.PLAY_CIRCLE_OUTLINE,
                        icon_size=16,
                        tooltip="Öffnen",
                        on_click=lambda _e, r=room: self._open_room_in_player(r),
                        style=ft.ButtonStyle(padding=ft.Padding(4, 4, 4, 4)),
                    ),
                    ft.PopupMenuButton(
                        icon=ft.Icons.MORE_HORIZ,
                        icon_size=16,
                        items=[
                            ft.PopupMenuItem(text=self._download_action_label(), on_click=lambda _e, r=room: self._start_room_download(r)),
                            ft.PopupMenuItem(text="Room-Link öffnen", on_click=lambda _e, r=room: self._open_room_link(r)),
                            ft.PopupMenuItem(text=self._favorite_action_label(room), on_click=lambda _e, r=room: self._toggle_favorite_room(r)),
                            ft.PopupMenuItem(text="Ähnliche Räume", on_click=lambda _e, r=room: self.show_similar_rooms(r)),
                        ],
                    ),
                ],
            ),
        ],
    ),
)
```

---

## Hinweise

- **Chip-Zustand lesen:** In `browser_actions.py` / `browser_fetch.py` alle Stellen suchen, die `self.tag_checks[tag].value` lesen → ersetzen durch `self._tag_chip_states.get(tag, False)`
- **Favorit-Stern aktualisieren:** `_toggle_favorite_room()` muss nach dem Toggle den `fav_star`-Text und dessen Farbe aktualisieren. Da der Stern pro Card im `entry`-Dict gespeichert werden muss, `entry["fav_star"] = fav_star` zum Return-Dict hinzufügen.
- **`cards_grid.child_aspect_ratio`:** Ggf. anpassen, da die Card durch die kleineren Buttons kürzer wird. Aktuell `0.56` → testen, ob `0.65` besser passt.
