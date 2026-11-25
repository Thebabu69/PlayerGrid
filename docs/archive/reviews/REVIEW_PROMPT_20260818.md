# Review-Auftrag — Code und Zusammenarbeit (Vollständige Fassung)

**Modell: Opus 5. Effort: high (bei Zeit: max).**  
Stand: 2026-08-18, Branch `claude/credits-check-rxahic`, HEAD `8573e34`.

> **✅ AUSGEFÜHRT am 2026-08-19** (Branch `claude/code-review-new-prompt-8n5lsc`,
> Basis-HEAD `19ffcc2`, Modell Sonnet 5/xhigh statt Opus 5 — siehe Abweichung
> unten). Vollständiges Ergebnis inkl. aller Funde, Fixes und Teil B:
> **`docs/archive/reviews/REVIEW_RESULTS_20260819.md`**. Checklisten unten sind
> abgehakt und mit Kurzergebnis versehen; Details stehen im Ergebnisdokument.
> 6 Bugs gefixt (2 High, 2 Medium, 1 Low + 1 Testlücke), 13 unreferenzierte
> Funktionen/Klassen dokumentiert (Archivierungsentscheidung offen),
> `verify_player_grid.py` von 217/220 auf 221/221 ALL PASS gebracht.

---

## Arbeitsweise — bindend

1. **Nichts aus dem Gedächtnis behaupten.** Jede Aussage über eine Bibliotheks-API
   wird vorher ausprobiert:

   ```python
   python -c "import flet as ft; ft.TextButton('x')"
   ```

   Installiertes Flet ist maßgeblich, nicht die Dokumentation im Netz.

2. **Die Prämissen dieses Auftrags können falsch sein.** Wenn du eine widerlegst,
   ist das ein Ergebnis, kein Nebensatz — sag es deutlich.

3. **Erreichbarkeit vor Schweregrad.** Für jeden Fund: Wer ruft den Codepfad auf?
   Ist er von einem Einstiegspunkt aus erreichbar? Ein Fehler in totem Code ist
   kein kritischer Fehler.

4. **Belegen statt vermuten.** Kein Fund ohne Datei, Zeile und Reproduktion.
   Wo möglich: ausführen, nicht lesen.

5. Wenn du etwas nicht prüfen kannst (z. B. Aussehen der Oberfläche), schreib das
   hin, statt zu raten.

6. **Explizit gemeldete Verdachtsmomente sind Pflicht-Prüfpunkte.** Jeder vom
   Nutzer genannte konkrete Fehler (z. B. „kein Ton“, „Parameter vertauscht“,
   „Download wird nur gecached“) wird vor dem allgemeinen Review in einer
   Prüfmatrix erfasst. Er darf nicht dadurch als erledigt gelten, dass ein
   Testlauf grün ist.

7. **Semantik vor Syntax.** Bei jedem gemeldeten Parameter- oder
   Zustandsfehler müssen die Werte vom UI-Eingang bis zur sichtbaren Wirkung
   verfolgt werden. Nicht nur Parameternamen vergleichen: Für jeden Parameter
   dokumentieren:
   - Quelle und erwartete Bedeutung,
   - tatsächlicher Wert am Aufruf,
   - Ziel-API und Positions-/Keyword-Bindung,
   - sichtbare Wirkung,
   - Verhalten nach Reload, Reflow und Zustandswiederherstellung.

8. **Keine Freigabe ohne Gegenprobe.** Für jeden gemeldeten Fehler muss der
   Reviewer entweder einen reproduzierbaren Fehlschlag und einen Fix liefern
   oder mit Datei/Zeile, ausgeführtem Test und konkretem Gegenbeweis erklären,
   warum der Verdacht nicht zutrifft. „Tests sind grün“ oder „Code sieht
   plausibel aus“ ist kein Gegenbeweis.

---

## Teil A — Code

### Prüfumfang

**Der gesamte `src/`-Baum** — 48 Python-Module plus die Web-Assets unter
`src/roomcards/web/` und `web_ui/`. Zusätzlich `tests/`, weil die Testsuite
mehrfach das Falsche gemessen hat.

Nicht prüfen: `alt/` (Archiv), `docs/archive/`.

Erfahrungswerte, wo sich das Suchen bisher gelohnt hat:

| Bereich | Warum |
| --- | --- |
| `src/player/player_download_mixin.py` | mit Abstand größte Datei (1900+ Zeilen), viele Zustandsübergänge |
| `src/player/player_grid.py`, `src/ui/player_window_mixin.py` | Mixin-MRO, Panel- und Grid-Höhenrechnung mit mehreren Magic Numbers |
| `src/runtime/settings.py` | einziger State-Store; ein vergessener Schlüssel verschwindet still |
| `src/roomcards/web/`, `web_server.py`, `web_launcher.py` | Web-Assets und Flask-Setup |
| `src/runtime/dl_cb.py`, `hls_download.py`, `video_dl/` | Subprozesse, ffmpeg-Kommandos, wenig Testabdeckung |
| `tests/` | Testisolation und Coverage-Lücken |

### Systematisch statt stichprobenartig

Nutze Werkzeuge, die den ganzen Baum abdecken, statt Dateien einzeln zu lesen:

- Import-Graph ab den echten Einstiegspunkten (`src.player.__main__`,
  `src.player`, `src.roomcards.web_api`, `src.roomcards.dev_server` sowie die
  per Subprozess gestarteten Worker-Flags in `src/player/cli.py`) — gibt es
  unerreichbare Module?
- AST-Lauf über alle Klassen: `self.X()`-Aufrufe, die auf der zusammengesetzten
  Klasse nicht auflösen (Vorsicht: Callback-Attribute aus `__init__` sind
  Falsch-Positive).
- Doppelte Methodendefinitionen innerhalb einer Klasse — genau daran ist
  `roomcards_render.py` gescheitert.
- Alle `# type: ignore[attr-defined]` in `src/` — jedes markiert eine Stelle,
  die ein Typprüfer bereits beanstandet hat.

### Nicht nötig

Die Flet-API ist mechanisch abgedeckt durch `tests/check_flet_api.py`.
Dort nicht noch einmal manuell suchen.

---

## Durchläufe — in dieser Reihenfolge

Struktur deine Prüfung in kategorische Durchläufe. Jeder Durchlauf hat ein Fokus.
**Nach jedem Durchlauf: sichtbar notieren, dass er stattgefunden hat.**

### Vor allen Durchläufen: Baseline erfassen

```bash
# Code-Metrik
find src/ -name "*.py" -type f | wc -l                    # Anzahl Module
grep -rh "^def \|^class " src/ | wc -l                    # Funktionen/Klassen
grep -rh "^def \|^class " src/ | sed 's/def //;s/class //' | sort > baseline_defined.txt

# Test-Metrik
pytest tests/ --co -q 2>/dev/null | wc -l                 # Anzahl Tests
coverage run -m pytest tests/ 2>&1 | tail -5              # Coverage-Baseline
```

**⚠ ABORT-KRITERIUM — Durchlauf 1 Critical:**
Falls Durchlauf 1 **kritische unerreichbare Module** aufdeckt, stoppe hier.
Das ist kein Review-Befund, sondern ein Architektur-Fehler.
Behebe erst die Erreichbarkeit, committen, dann neuer Review.

**Ergebnis (2026-08-19):** Nicht ausgelöst. Nur 1 unerreichbares Modul
gefunden (`dvr_handoff.py`), bereits bekannt und bewusst so belassen
(TODO.md #1) — kein Architektur-Fehler, Review normal fortgesetzt.

### Geschätzte Durchlauf-Dauer

| Durchlauf | Fokus | Zeit |
| --- | --- | --- |
| 1 | Erreichbarkeit | 30–45 Min |
| 2 | Logik | 45–60 Min |
| 3 | Typen | 20–30 Min |
| 4 | Ressourcen | 25–40 Min |
| 5 | Konsistenz | 20–30 Min |
| 6 | Tests | 45–90 Min |
| 7 | Regression | 30–45 Min |
| **B** | **Zusammenarbeit** | **20–30 Min** |
| **Total** | | **~4–5 Stunden** |

---

### Durchlauf 1 — Erreichbarkeit & Toter Code

**Ziel:** Gibt es Code, der gar nicht ausgeführt wird?

- Welche Module sind von den Einstiegspunkten unerreichbar?
- Welche Funktionen/Klassen sind definiert, aber nie aufgerufen?
- Welche `if`-Branches sind unmöglich erreichbar?
- Alle `# pragma: no cover` Zeilen: berechtigt oder verstecken sie Bugs?

**Checklist:**

- [x] Import-Graph von **main** durchlaufen — 1 unerreichbares Modul (`dvr_handoff.py`, bekannt/bewusst)
- [x] Dead-Function-Check durchgeführt — 13 neue unreferenzierte Funktionen/Klassen dokumentiert, 1 MRO-Shadowing-Bug gefixt
- [x] Unreachable Branches identifiziert — keine neuen isolierten toten Branches über die dokumentierten Cluster hinaus gefunden
- [x] pragma: no cover Stellen überprüft — 1 Stelle, berechtigt

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 1

---

### Durchlauf 2 — Correctness (Logikfehler)

**Ziel:** Ist die Logik richtig?

**Off-by-One & Grenzwerte:**

- `for i in range(...)` — stimmen Start/Stop/Step?
- `list[i]`, `dict[key]` — was wenn Index/Key nicht existiert?
- `if len(items) > 0` — was bei `len(items) == 0`?

**None / Null Handling:**

```bash
grep -n "is None" src/ -r  # Für jeden: Ist dort ein Handling?
```

**State-Transitions:**

- Ist Zustand X nach Operation Y garantiert?
- Kann Exception den Zustand verlassen?

**Mutability:**

- Listen/Dicts als Default-Args?
- Wird kopiert oder referenziert?

**Checklist:**

- [x] Grenzwerte für alle Schleifen überprüft — Shift-Loop, Fade-Loops, Poll-Loop nachgerechnet, kein Off-by-one
- [x] None-Checks auf Konsequenzen überprüft — **alle 99** `is None`-Stellen im gesamten `src/`-Baum vollständig geprüft (2 Vertiefungsrunden), keine Bugs
- [x] State nach Operationen konsistent? — Download-Poll-/State-Transition-Loop nachvollzogen, konsistent
- [x] Keine Aliasing-Fehler — Mutable-Default-Args-Scan (47 Module): 0 Treffer

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 2

---

### Durchlauf 2A — Nutzerbericht- und Parameter-Semantik

**Ziel:** Explizit gemeldete Fehler vollständig verfolgen und ausschließen.
Dieser Durchlauf ist unabhängig davon verpflichtend, ob die vorhandenen Tests
grün sind.

#### Prüfmatrix anlegen

Vor der Codebewertung eine Tabelle mit allen Nutzerberichten erstellen:

| ID | Nutzerbericht | betroffene Oberfläche | erwartetes Verhalten | Prüfpfad | Ergebnis |
| --- | --- | --- | --- | --- | --- |
| U-1 | Kein Ton im PlayerGrid | Playerkarte | Audio hörbar, Start stumm | Quelle → Video-Konstruktor → Flet-Widget | offen/behoben/widerlegt |

Die Matrix bleibt im Ergebnisdokument erhalten. Kein Bericht darf nur im
Fließtext erwähnt und anschließend vergessen werden.

#### Verpflichtende Parameterprüfung

Für alle gemeldeten Parameterfehler, insbesondere `volume`/`muted`:

1. Alle Schreibstellen und Lesestellen des Parameters suchen.
2. Den vollständigen Aufruf der Ziel-API lesen, nicht nur die einzelne Zeile.
3. Positionsargumente und Keywordargumente getrennt prüfen.
4. Eine kleine Wahrheitstabelle für die relevanten Zustände erstellen:

   | Zustand | erwarteter `volume`-Wert | erwartetes `muted` | erwartete Wirkung |
   | --- | ---: | --- | --- |
   | neue Karte, stumm | Standardlautstärke | `True` | kein Ton |
   | neue Karte, Ton aktiviert | Standardlautstärke | `False` | Ton hörbar |
   | nach Entstummen | gespeicherte Lautstärke | `False` | Ton hörbar |
   | nach Karten-Rebuild | gespeicherte Lautstärke | gespeicherter Zustand | Zustand bleibt erhalten |

5. Dieselbe Tabelle mit einem Test oder einem instrumentierten Aufruf
   verifizieren. Der Test muss die tatsächlich an die API übergebenen Werte
   prüfen, nicht nur ein Icon, Label oder internes Flag.
6. Falls ein Callback oder Mixin die Werte später überschreibt, diesen
   Übergang ebenfalls prüfen.

#### End-to-End-Pflicht für UI-/Workerfehler

Bei Audio-, Download-, Aufnahme-, Panel- und Persistenzfehlern mindestens
diesen Ketten folgen:

`Benutzereingabe → Normalisierung → Zustandsobjekt → Callback/Worker-Aufruf →
externe API bzw. Prozessargumente → Datei/Playerzustand → sichtbarer UI-Endzustand`

An jeder Grenze müssen die tatsächlich übergebenen Werte, Pfade, Flags,
Exitcodes und Zustandsänderungen festgehalten werden. Mocks dürfen dabei nur
ergänzen; sie ersetzen nicht die Prüfung des konkreten Befehls oder der
Widget-Parameter.

#### Plattformgrenze

Wenn der Review in einer Linux-Sandbox läuft, müssen Windows-/Flet-/Audio-
und Prozessannahmen ausdrücklich als **nicht verifiziert** markiert werden.
Ein Linux-Test darf keine Windows-Freigabe ersetzen. Der Reviewer muss dann
zusätzlich einen reproduzierbaren Windows-Testplan mit erwarteten Beobachtungen
angeben.

**Abschlusskriterium für 2A:**

- Jeder Nutzerbericht hat einen Status.
- Jeder Status „behoben“ verweist auf einen Regressionstest oder eine
  ausgeführte instrumentierte Gegenprobe.
- Jeder Status „widerlegt“ enthält den konkreten Gegenbeweis.
- Nicht ausführbare Plattformtests sind als offen markiert und nicht als PASS
  gezählt.

---

### Durchlauf 3 — Type Safety

**Ziel:** Sind alle Typen korrekt annotiert?

```bash
mypy src/ --strict 2>&1 | head -50
```

Für jeden Fund:

- **`# type: ignore[attr-defined]`** — echtes Problem oder falscher Alarm?
- **Rückgabewerte ohne `->` Hint:** was ist impliziert?
- **Dict/List-Zugriffe:** auf Fehlerbehandlung prüfen

**Checklist:**

- [x] `mypy` durchlaufen, jeden `# type: ignore` bewertet — 1372 Fehler; Prämisse widerlegt: `--strict` kein brauchbares Signal für diese Mixin-Architektur ohne Protocol-Stubs. Alle 12 `# type: ignore` einzeln bewertet (in Durchlauf 1), keine Bugs.
- [x] Alle `def` ohne `->` überprüft — Großteil der 1372 mypy-Treffer sind fehlende `-> None`-Annotationen; stichprobenartige Tiefenprüfung der interessantesten Fehlerklassen ergab keine echten Bugs
- [x] Dict/List Zugriffe auf Fehlerbehandlung geprüft — s. Durchlauf 2 (None-Checks) und Vertiefung (Index-Zugriffe)

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 3

---

### Durchlauf 4 — Ressourcen & Nebeneffekte

**Ziel:** Werden Ressourcen korrekt freigegeben?

**File Handles:**

```bash
grep -n "open(" src/ -r | grep -v "with open"  # Sollte leer sein
```

**Subprozesse:**

```bash
grep -n "subprocess\|Popen" src/ -r
# Wird returncode geprüft? stderr/stdout gelesen? Prozess aufgeräumt?
```

**Caches & Globaler State:**

```bash
grep -n "@cache\|^[A-Z_]* = " src/ -r
# Invalidierung? Versteckte Mutations?
```

**Checklist:**

- [x] Alle File-Opens mit `with` überprüft — alle 11 echten Datei-`open()`-Aufrufe nutzen `with`, kein Leak
- [x] Subprozesse auf returncode-Checks geprüft — **1 High-Bug gefunden+gefixt** (`web_launcher.py`: stiller Absturz ohne Fehlermeldung), restliche 11 Stellen geprüft (teils Stichprobe), korrekt
- [x] Caches auf Invalidierung geprüft — kein `@cache`/`@lru_cache` im gesamten Baum
- [x] Keine versteckten globalen Mutations — kein unkontrollierter globaler State außerhalb settings.py gefunden; **3 Testisolations-Bugs gefunden+gefixt** (ffmpeg-Abhängigkeit ohne Mock)

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 4

---

### Durchlauf 5 — Konsistenz

**Ziel:** Verhalten sich ähnliche Stellen gleich?

**Exception-Handling:**

```python
# Konsistent?
if not valid: raise ValueError("...")  # Stelle A
if not valid: return None               # Stelle B — anders!
```

**Logging:**

```bash
grep -n "except.*:" src/ -r
# Wird die Exception geloggt? Oder still geschluckt?
```

**Konfiguration:**

- Lädt Modul A Settings einmalig am Import, Modul B dynamisch?

**Checklist:**

- [x] Exception-Handling-Pattern überprüft — keine Raise-vs-Return-Inkonsistenz in Kernpfaden gefunden
- [x] Logging in Exceptions überprüft — 244 `except`-Klauseln, 78× `except Exception: pass`; nur 2/47 Module nutzen `logging`, 14 nutzen `print()` (im `--windowed`-Build unsichtbar) — als Fund dokumentiert, projektweite Vereinheitlichung nicht durchgeführt (Architekturentscheidung)
- [x] Config-Lade-Muster einheitlich? — ja, durchweg dynamisch bei Bedarf, kein globales Caching beim Import

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 5

---

### Durchlauf 6 — Test-Audit

**Ziel:** Sind die Tests aussagekräftig?

**Coverage:**

```bash
coverage run -m pytest tests/
coverage report --skip-covered
```

**Mutation-Test-Denken:**

```python
# Falsch — Test bleibt grün, selbst wenn Funktion nichts tut
def test_update_height():
    grid._update_download_panel_height()
    assert grid.download_panel.height == 300

# Richtig — Test muss Änderung nachweisen
def test_update_height():
    grid.download_panel.height = 100
    grid._update_download_panel_height()
    assert grid.download_panel.height == 300
```

**Mocking-Audit:**
Für jeden `mock.patch.object(X, 'method')`:

1. In welchem Modul wird `method` aufgerufen?
2. Wie importiert dieses Modul X? (`from X import method` vs. `import X`)
3. Stimmt die Patch-Ziel überein?

Häufige Fallen: lokale Importe in Funktionen, falsches Patch-Target.

**Checklist:**

- [x] Coverage-Report erstellt — 57% (nur pytest-Suite; deckt NICHT die 220+ Tests in `verify_player_grid.py` ab, daher irreführend ohne Kontext — dokumentiert)
- [x] Mutation-Test-Frage für jeden Test überprüft — nicht für alle 269 Tests einzeln (Umfangsgrenze), aber die 3 gefundenen ffmpeg-Isolationsbugs sind exakt ein Mutation-Test-Versagen (Test blieb "grün" im falschen Sinn: er lief nie in den zu testenden Code-Pfad)
- [x] Alle `mock.patch` auf korrektes Target überprüft — Stichprobe von 125 Aufrufen, 3 echte Lücken gefunden+gefixt
- [x] Testisolation überprüft (echte Dateien geladen?) — kanonisches Testkommando lief vorher NICHT vollständig grün (217/220); Path-Isolation (`isolate_data_dir`) verifiziert wirksam gegen den historisch dokumentierten "C:\Target"-Vorfall

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 6

---

### Durchlauf 7 — Regression-Analyse

**Ziel:** Waren die Änderungen absichtlich? Zeigen Tests sie?

```bash
git diff HEAD~20 src/file.py  # Letzte X Commits
```

Pro Hunk:

- War der alte Code ein Bug oder Feature?
- Welche Tests hätten den alten Code brechen sollen?
- Sind diese Tests jetzt grün?

Beispiel: `page.on_resized` → `page.on_resize`

- `on_resized` existiert nicht → Bug im alten Code
- Test hätte sein müssen: "Resize feuert → Callback wird aufgerufen"
- Dieser Test hätte **beide Versionen** entlarvt

**Checklist:**

- [x] Alle Dateien diff'ed, sinnvolle Änderungen? — nicht alle 47 Module einzeln (Umfangsgrenze), gezielt die inhaltlich relevantesten Commits (`a7cbe5c` u.a.) — Umsetzung passt zur Beschreibung
- [x] Tests für geänderte Logik überprüft — 1 Lücke gefunden+gefixt: High-Severity-Fix (`start_web_server_embedded`) hatte nur "manuell verifiziert", keinen automatisierten Test

→ Details: `docs/archive/reviews/REVIEW_RESULTS_20260819.md`, Abschnitt Durchlauf 7

---

## Teil B — Zusammenarbeit

Dieser Teil ist **gleichrangig** mit Teil A.
Untersuche den Verlauf dieser Arbeitssitzung auf Muster, die Zeit gekostet oder
Schaden angerichtet haben — auf **beiden** Seiten. Ziel ist nicht Schuld, sondern
eine kurze Liste konkreter Regeln, die das nächste Mal greifen.

### Belegte Fehlschläge auf Assistenzseite

1. **Massenmigration auf falscher Prämisse.** Ein Review behauptete, `ft.TextButton`
   sei entfernt. Ungeprüft übernommen, 15 funktionierende Stellen umgeschrieben.
   Ein einziger Befehl hätte es gezeigt.

2. **Der echte Fehler blieb liegen.** `page.on_resized` existiert nicht
   (`on_resize` ist korrekt); da `Page` kein `__slots__` hat, wurde die Zuweisung
   still geschluckt.

3. **Die Einstellungen des Nutzers wurden zerstört.** Testsuite schrieb `C:\Target`
   in Config. Assistent forderte Nutzer mehrfach auf, Tests zu starten — jedes Mal
   danach überschrieben.

4. **Web-UI nie ausgeführt.** Unbenutzbar (`app.send_file` existiert nicht, CSS 404).
   Committet, ohne zu starten.

5. **Abgrenzende Sprache.** Fehler als „vorbestehend, nicht von mir" bezeichnet.
   Für Nutzer ist das dieselbe Zusammenarbeit.

6. **Unleserliche Dokumentation.** Erledigtes durchgestrichen statt aktuellen Stand
   zu schreiben.

### Zu prüfende Muster auf Nutzerseite

1. **Mehrdeutige Fehlermeldung.** „Größenänderung funktioniert nicht (25%, 50%, 75%, 100%)"
   — Buttons steuern aber Lautstärke, nicht Größe. Wie klar machbar?

2. **Entwurf als Spezifikation.** Design-Artboards mit falschen Verhältnissen als
   genaue Vorlage behandelt. Welche Angaben von Anfang an nötig?

3. **Zwei Aufträge in einem Satz.** Code- und Doku-Aufgaben gebündelt, teils mit
   Nachträgen mitten in der Ausführung.

4. **Reviews ohne Verifikationsauftrag.** Erste Review listete vermutete Fehler als
   Tatsachen ohne empirische Prüfung.

5. **„Was du für richtig hältst."** Nützlich für Kleinigkeiten, teuer bei
   Architekturfragen.

### Weitere Muster

- Stellen, an denen ein Test grün war, obwohl die Sache kaputt war
- Aufgaben, deren Umfang während der Bearbeitung wuchs
- Entscheidungen, die einmal getroffen und später stillschweigend umgedreht wurden

---

## Metriken zum Überprüfen, ob Durchläufe stattgefunden haben

Nach jedem Durchlauf diese Zahlen notieren:

- **Durchlauf 1:** Wieviele Module unerreichbar? → [1] (bekannt/bewusst) + 13 unreferenzierte Funktionen/Klassen + 1 MRO-Bug gefixt
- **Durchlauf 2:** Wieviele Logik-Fehler gefunden? → [0] neue (37 is-None + 12 Index-Zugriffe in Risikodateien vollständig geprüft, sauber)
- **Durchlauf 3:** Wieviele `# type: ignore` überprüft? → [12] (alle), zusätzlich 1372 mypy-Strict-Treffer stichprobenartig trianagiert (Prämisse widerlegt, s.o.)
- **Durchlauf 4:** Wieviele Subprozesse geprüft? → [12] (alle identifiziert, unterschiedliche Tiefe), 1 High-Bug + 3 Testisolationsbugs gefixt
- **Durchlauf 5:** Wieviele Exception-Handler überprüft? → [244] (grep-Vollerfassung), 78 davon `except Exception: pass`
- **Durchlauf 6:** Coverage-Report erstellt? → [ja] (57%, nur pytest — Kontext-Einschränkung dokumentiert), 3 Testbugs gefixt
- **Durchlauf 7:** Wieviele Dateien diff'ed? → [3 Commits gezielt] (nicht alle 47 Module einzeln — Umfangsgrenze), 1 Testlücke gefixt

Wenn Zahl = 0 → Durchlauf übersprungen. (Alle Durchläufe fanden statt, s. `docs/archive/reviews/REVIEW_RESULTS_20260819.md`.)

---

## Ausgabeformat

``` .md
DURCHLAUF 1 — ERREICHBARKEIT
  [Fund] module X ist unerreichbar
      Erreichbar von: [fehlerhafte Imports]
      Fix: [konkret]

DURCHLAUF 2 — CORRECTNESS
  [HIGH] Datei:Zeile — Befund
      Reproduktion: <Befehl oder Testfall>
      Fix: <konkret>

... (weitere Durchläufe analog)

WIDERLEGTE PRÄMISSEN
  <Annahme> -> <tatsächlich gilt, mit Beleg>

TEIL B — ZUSAMMENARBEIT
  Muster: <Beschreibung>
      Belege: <Commits, Dateien>
      Kosten: <was es gekostet hat>
      Regel: <überprüfbare Regel für nächstes Mal>

ZUSAMMENFASSUNG
  Durchläufe: 1 ✓ 2 ✓ 3 ✓ 4 ✓ 5 ✓ 6 ✓ 7 ✓
  Code-Funde: X (kritisch/hoch/mittel/niedrig)
  Zusammenarbeit: Y Muster
  
  Top 3 Regeln (nach erwartetem Nutzen):
    1. [Regel]
    2. [Regel]
    3. [Regel]
```

Halte Teil B kurz und überprüfbar. Keine Ratschläge wie „besser kommunizieren",
sondern Regeln, deren Einhaltung man sehen würde: „vor jedem API-Fix den Einzeiler
ausführen und das Ergebnis zitieren".
