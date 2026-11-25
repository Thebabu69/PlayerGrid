# `src/ui/` — Benutzeroberfläche

Dieses Paket enthält Flet-Rendering, Fenster, Dialoge und UI-nahe
Integrationslogik. Fachlogik, Persistenz und Worker bleiben in
`src/player/`, `src/roomcards/` beziehungsweise `src/runtime/`.

| Datei | Verantwortlichkeit |
| --- | --- |
| `player_render_mixin.py` | Koordination der Playerkarten, Medienwidgets, Lifecycle & Kinomodus |
| `player_menu_builder.py` | Aufbau und Verwaltung der Menüleisten (Datei, Verlauf, Downloads, Roomcards) |
| `player_window_mixin.py` | Fenster, Layout, Resize und Lifecycle |
| `player_dialogs_mixin.py` | Dialoge und Benutzerinteraktionen |

Die Referenzübernahme betrifft insbesondere Session-Lifecycle, Player-Kacheln
und Reflow. Arbeitspakete, MRO-Grenzen und Abnahmen stehen im
[Referenzvergleich und Umsetzungsplan](../../docs/active/PLAYERGRID_REFERENZVERGLEICH_UND_UMSETZUNGSPLAN.md).

*(Hinweis: `player_card_controls.py` und der alte Flet-Roomcards-Renderpfad `browser_render.py` wurden archiviert; aktiv ist die HTML/JS Web-UI).*

Bei Änderungen an einer sichtbaren Aktion ist die vollständige Kette zu prüfen:

```text
UI-Ereignis → Handler/Argumente → Zielobjekt oder Callback
→ sichtbarer/persistenter Endzustand
```

Die projektübergreifende Prüfmethodik steht in
[`../../docs/archive/REUSABLE_VERIFICATION_PLAYBOOK.md`](../../docs/archive/REUSABLE_VERIFICATION_PLAYBOOK.md).
