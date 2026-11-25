# Wiederverwendbarer Verifikationsleitfaden

Dieses Dokument beschreibt keinen einzelnen Test-Runner, sondern ein
projektübertragbares Verfahren. Es soll Fehler finden, bei denen eine
Funktion zwar scheinbar ausgelöst wird, aber falsche Werte weitergibt, den
Zustand zurücksetzt, nur teilweise arbeitet oder keinen echten Endzustand
erzeugt.

## Gesamtmodell

```mermaid
flowchart TD
    A[Anforderung oder Fehlerbericht] --> B[Aktions- und Risikoinventur]
    B --> C[Modulgrenzen festlegen]
    C --> C1[Frontend / UI]
    C --> C2[Backend / API]
    C --> C3[Persistenz]
    C --> C4[Worker / Prozesse]
    C --> C5[Integration]
    B --> D[Testvertrag mit Checkpoints]
    D --> E[Red-Gegenprobe]
    E --> F[Implementierung]
    F --> G[Echte Verarbeitung]
    G --> H[Trace und Endzustand]
    H --> I[Mutation- und Fehlerpfad]
    I --> J[Green-Nachweis]
    J --> K[Dokumentation und Änderungsnachweis]
    K --> L[README / Index / Matrix / Historie]
```

Die Struktur verhindert zwei typische Probleme gleichzeitig: fehlende
Funktionsnachweise und unnötig große, schwer lesbare Quelldateien. Der
Testvertrag entsteht vor oder gemeinsam mit der Implementierung; die
Dokumentation verweist auf die zuständige Modul- und Evidenzstelle.

## Grundsatz

Jede überprüfte Funktion wird als Kette beschrieben:

```text
Ereignis/Eingabe
→ Normalisierung
→ Funktions-/Methodenaufruf
→ übergebene Argumente
→ Zielobjekt/Worker/Request
→ Zwischenzustand
→ Ausgabe/Nebenwirkung
→ sichtbarer oder persistenter Endzustand
```

Ein Test ist erst beweiskräftig, wenn die für den Fehler relevanten
Übergänge beobachtet und mit Erwartungen verglichen wurden. Ein Mock darf
dabei nur eine externe Grenze ersetzen. Er darf nicht die zu prüfende
Transformation, Zustandsänderung oder Zielübergabe ersetzen.

## Fehlerkategorien und Standardabläufe

| Kategorie                      | Typischer Fehler                                                                               | Pflichtige Beweispunkte                                                                 |
| ------------------------------ | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| **Verdrahtung/Dispatch**       | Button, Event, Menü oder Timer ruft nichts, die falsche Funktion oder falsche Argumente auf    | Ereignis, Handlername, Argumente, Rückgabe/Callback                                     |
| **Daten-/Argumentübergabe**    | Wert wird verändert, vertauscht, abgeschnitten oder am Ziel falsch gesetzt                     | Eingabe, normalisierte Eingabe, Zielargumente, Zielobjektwerte                          |
| **Zustand/Transition**         | Erfolg, Fehler, Abbruch oder Wiederholung hinterlässt falschen Zustand                         | Zustand vor/nach jedem Übergang, Fehler- und Retry-Pfad                                 |
| **Asynchronität/Rennen**       | Alte Antwort überschreibt neue Auswahl; parallele Aktion wird doppelt ausgeführt               | Sequenznummer/Korrelation, Reihenfolge, akzeptierte Antwort, Endzustand                 |
| **Persistenz/Rebuild**         | Einstellung/Löschung wird nicht gespeichert oder beim Neuaufbau überschrieben                  | gespeicherter Datensatz, Neustart, erneutes Laden, UI-Zustand                           |
| **Darstellung/Endzustand**     | Interne Funktion läuft, Benutzer sieht/hört aber falsche oder keine Wirkung                    | echtes Widget/DOM/Datei/Audio-Merkmal, nicht nur Callback                               |
| **Datei-/Medienausgabe**       | Download/Export/Recording erzeugt falsche, leere oder beschädigte Ausgabe                      | Pfad, Existenz, Größe, Format, Hash oder deterministische Inhaltsprüfung                |
| **Prozess-/Lifecycle**         | Worker startet nicht, bleibt hängen, stirbt zu früh oder wird nicht beendet                    | PID/Exitcode, Startargumente, Heartbeat, Cleanup, Wiederanlauf                          |
| **Fehlerbehandlung**           | Ausnahme wird verschluckt oder Erfolg wird trotz Fehler angezeigt                              | absichtlich ausgelöster Fehler, sichtbare Fehlermeldung, unveränderter sicherer Zustand |
| **API-/Runtime-Vertrag**       | falsches Attribut, veraltete API oder unvereinbare Version                                     | Prüfung gegen installierte Runtime, konkrete Attribute/Signaturen                       |
| **Accessibility/Tastatur**     | Aktion ist mit Maus möglich, aber nicht per Tastatur, Fokus oder Screenreader                  | Rolle, Name, ARIA-Zustand, Tab-Reihenfolge, Enter/Escape und Kontrast                   |
| **Responsive/DPI/Layout**      | Controls verschwinden, überlappen oder werden unbedienbar                                      | mehrere Viewports, Fenstergrößen, DPI/Zoom, Überlauf und Klickfläche                    |
| **Browser-/Plattformmatrix**   | Verhalten weicht zwischen Browser, WebView, Desktop oder Runtimeversion ab                     | definierte Zielmatrix, gleiche Aktion und gleiche Endzustände pro Ziel                  |
| **Medien-/Hardwaregrenze**     | Parameter sind korrekt, aber Codec, Audiotrack, Gerät oder Hardware verhindert Ausgabe         | Medienmerkmale, Playerstatus, messbares Audio/Video soweit verfügbar                    |
| **Abbruch/Retry/Parallelität** | Abbruch hinterlässt Prozess/Datei, Retry dupliziert oder parallele Aktionen überschreiben sich | Cancellation, Wiederholung, Duplikatschutz, Cleanup und Korrelation                     |
| **Migration/Kompatibilität**   | alte, fehlende oder beschädigte Einstellungen werden falsch übernommen                         | Fixtures für Versionen, Normalisierung, Backup/Fehlerzustand und Neustart               |
| **Sicherheit/Datenschutz**     | HTML, Pfade, URLs, Shellargumente oder Trace-Artefakte sind unsicher                           | adversariale Eingaben, Escaping, erlaubte Pfade und redigierte Evidenz                  |
| **Performance/Ressourcen**     | Funktion arbeitet bei realer Menge, Dauer oder Parallelität nicht mehr korrekt                 | definierte Last, Zeitbudget, Speicher/Threads/Handles und Cleanup                       |
| **Testqualität**               | Test würde einen absichtlich eingebauten Fehler nicht erkennen                                 | Mutation/Gegenprobe, Coverage der Aktionsinventur und unabhängige Evidenz               |

Ein Befund darf mehreren Kategorien angehören. Die Kategorie beschreibt die
Struktur des Fehlers, nicht die betroffene Datei.

## Testablauf mit zweifelsfreier Evidenz

### 1. Testfallvertrag

Vor der Implementierung werden folgende Daten festgehalten:

```yaml
id: audio-volume-rebuild
category: data-transfer
input:
  requested_volume: 75
  requested_muted: false
precondition:
  player_exists: true
expected_checkpoints:
  - normalized_volume == 75
  - player_constructor.volume == 75
  - player_constructor.muted == false
  - persisted_volume == 75
  - rebuilt_player.volume == 75
end_state:
  visible_control: "Ton an"
  target_state: "volume=75, muted=false"
```

Der Vertrag trennt Eingabe, Zwischenwerte und Endzustand. Dadurch kann ein
Test nicht grün werden, weil nur irgendein Callback ausgelöst wurde.

### 2. Deterministische Testdaten

- Minimale echte Datenstrukturen statt breit gefächerter Mocks.
- Bekannte Grenzwerte: leer, null, 0, maximal, ungültig, doppelt.
- Kontrollierte Zeit, Zufallswerte, Netzwerkantworten und Prozessumgebung.
- Bei Dateien: feste Bytes, kanonisches JSON oder eine kleine Referenzdatei.

Hashes sind für unveränderliche Binär- oder Textausgaben geeignet:

```python
assert sha256(output.read_bytes()).hexdigest() == EXPECTED_SHA256
```

Bei Ausgaben mit Zeitstempeln, IDs oder Plattformpfaden müssen zuerst diese
variablen Felder kanonisiert oder separat geprüft werden. Ein Hash allein
beweist sonst nur, dass irgendeine deterministische Abweichung vorliegt.

### 3. Echte Verarbeitung an der kleinsten sinnvollen Grenze

Die zu prüfende Logik läuft echt. Ersetzt werden nur externe Grenzen, die
nicht Teil der Aussage sind:

- HTTP: kontrollierter lokaler Server statt gefälschter interner Antwort.
- Browser: echtes HTML/JavaScript mit Playwright statt DOM-Mock.
- Flet/GUI: echtes Widgetmodell oder ein Testadapter, der unbekannte
  Attribute nicht stillschweigend akzeptiert.
- Worker: echter Prozessstart mit Testwerkzeug und kontrolliertem Input.
- Dateisystem: temporäres Verzeichnis, echte Dateioperationen.
- Audio/Video: überprüfbare Playerparameter und, wenn möglich, kleine
  deterministische Medienprobe.

### 4. Beweispunkte explizit erfassen

Jeder relevante Übergang erzeugt ein strukturiertes Ereignis, nicht nur
freien Text:

```json
{
  "test_id": "audio-volume-rebuild",
  "seq": 4,
  "event": "target.player_created",
  "data": { "volume": 75.0, "muted": false }
}
```

Pflichtfelder sind `test_id`, monotone `seq`, `event` und die für den
Testvertrag relevanten Daten. Geheimnisse, vollständige URLs mit Tokens und
personenbezogene Daten werden redigiert.

Ein Test muss sowohl die Ereignisfolge als auch die Werte prüfen:

```python
assert [event["event"] for event in trace] == [
    "ui.action",
    "input.normalized",
    "target.player_created",
    "state.persisted",
]
assert trace[2]["data"] == {"volume": 75.0, "muted": False}
```

### 5. Endzustand und Gegenprobe

Nach der Zwischenkette wird die reale Wirkung geprüft: DOM/Widget,
Playerzustand, erzeugte Datei, Prozessstatus, persistierte Einstellung oder
sichtbare Fehlermeldung. Zusätzlich wird mindestens eine negative oder
mutierte Variante ausgeführt:

- Handler entfernt oder falscher Handlername
- Argument vertauscht oder Grenzwert verändert
- Antwort verspätet/vertauscht
- Speichern übersprungen
- Worker mit Exitcode ungleich null

Die Gegenprobe muss rot werden. Andernfalls ist der Test zu oberflächlich.

## Vollständige Prüfbereiche

Diese Bereiche werden bei jedem neuen Projekt als Checkliste bewertet. Ein
Bereich darf als „nicht zutreffend“ markiert werden, muss dann aber mit
Begründung und verbleibender Grenze dokumentiert werden.

### Oberfläche und Bedienung

- jede sichtbare Aktion in einer Aktionsinventur erfasst
- Maus, Tastatur, Fokus, Enter, Escape und relevante Shortcuts
- Rollen, zugängliche Namen, `aria-*`, Fokusreihenfolge und Kontrast
- normaler, Hover-, Focus-, Active-, Disabled-, Loading-, Fehler- und Leerzustand
- responsive Größen, Zoom, DPI, Überlauf, Scrollen und Touch-/Pointer-Flächen
- Light/Dark/High-Contrast-Theme und lokalisierte Texte
- echte Widget-/DOM-Eigenschaften statt nur Screenshots

### Daten, Zustände und Nebenwirkungen

- leere, ungültige, doppelte, sehr große und adversariale Eingaben
- Normalisierung, Defaults, Grenzwerte und Typkonvertierungen
- korrekte Argumente am Zielobjekt, nicht nur am Handler
- Erfolg, Fehler, Abbruch, Retry, Wiederholung und konkurrierende Aktionen
- keine alten Antworten, Reservierungen oder Zwischenzustände nach einem Fehler
- sichtbare und persistente Endzustände nach Rebuild und Neustart

### Netzwerk, Medien und Prozesse

- Requestmethode, URL, Header, Query, Payload, Status und Response
- Timeout, Offline, 4xx/5xx, langsame und vertauschte Antworten
- Workerargumente, Exitcode, stdout/stderr, PID, Heartbeat und Cleanup
- Datei existiert, ist vollständig, hat erwartetes Format und ggf. Referenzhash
- Audio-/Videotrack, Codec, Lautstärke, Mute, Wiedergabestatus und Streamende
- echte Hardware-/Providergrenzen als gesonderte, klar markierte Tests

### Kompatibilität, Sicherheit und Betrieb

- installierte API-/Runtimeversionen und relevante Zielplattformen
- alte/fehlende/defekte Persistenzdaten und Migrationen
- Pfad-, URL-, HTML-, Shell- und Eingabe-Sicherheitsgrenzen
- keine Geheimnisse oder personenbezogenen Daten in Traces und Screenshots
- definierte Last, Laufzeit, Speicher, Threads, Handles und wiederholte Starts
- App-, Fenster-, Browser-, Worker- und Subprozess-Lifecycle

### Qualität der Tests

- Testvertrag mit erwarteten Checkpoints vor der Implementierung
- mindestens eine absichtlich fehlschlagende Mutation/Gegenprobe
- keine stillschweigend unbekannten Attribute durch permissive Mocks
- echte Verarbeitung an der kleinsten sinnvollen Grenze
- reproduzierbare Zeit, Zufallswerte, Netzantworten und Testdaten
- maschinenlesbarer Trace plus menschenlesbarer Fehlerbericht
- klare Kennzeichnung von lokal bewiesen, extern unbewiesen und nicht zutreffend

## Artefaktstruktur

Ein wiederverwendbarer Runner legt pro Testfall und Lauf eine gleichartige
Struktur an:

```text
artifacts/<run-id>/<test-id>/
  contract.yaml
  trace.jsonl
  result.json
  console.log
  network.jsonl
  screenshot-before.png
  screenshot-after.png
  trace.zip
  files/
  processes.json
  mutation/
    expected-failure.json
```

Binär- und Bildartefakte werden nur bei Bedarf oder Fehlern erzeugt. Der
maschinenlesbare Bericht enthält mindestens Test-ID, Kategorie, Ziel,
Start-/Endzeit, Checkpoints, Ergebnis, Artefaktpfade und Rest-Risiken.
Geheimnisse werden vor dem Schreiben redigiert.

## Projektübergreifender Abschluss

Ein Bereich gilt nur dann als abgeschlossen, wenn:

1. die Aktionsinventur die betroffenen Aktionen vollständig listet,
2. jeder relevante Übergang im Testvertrag festgelegt ist,
3. der positive Ablauf mit echter Verarbeitung grün ist,
4. Fehler-, Abbruch-, Wiederholungs- und Neustartpfade geprüft sind,
5. eine absichtliche Mutation den Test rot werden lässt,
6. die erwarteten Checkpoints maschinenlesbar vorliegen,
7. externe Grenzen und Rest-Risiken ausdrücklich dokumentiert sind.

## Evidenzbericht

Jeder Testlauf erzeugt maschinenlesbare und menschenlesbare Evidenz:

```text
TEST START id=audio-volume-rebuild
CHECKPOINT PASS seq=1 event=ui.action
CHECKPOINT PASS seq=2 event=input.normalized data=volume:75
CHECKPOINT PASS seq=3 event=target.player_created data=volume:75,muted:false
CHECKPOINT PASS seq=4 event=state.persisted
END STATE PASS target=volume:75,muted:false
MUTATION PROBE PASS expected_failure=wrong-player-volume
TEST PASS id=audio-volume-rebuild
```

Ein Gesamt-`PASS` ohne die erwarteten Checkpoints ist ungültig. Der Runner
muss fehlende Marker, falsche Reihenfolge, falsche Werte, Exitcodes und
fehlende Artefakte als Fehler behandeln. Bei Fehlern werden Trace,
relevante Payloads, Dateiinformationen und Prozessdaten als Artefakte
gespeichert; Geheimnisse werden vorher entfernt.

## Auswahl der Testebene

```text
reine Transformation       → Unit-Test mit echten Minimaldaten
Widget-/DOM-Verhalten      → echter Widget-/Playwright-Test
Request-/Callback-Kette    → lokaler echter Server plus Integrationstest
Datei-/Medienergebnis      → echter Worker/Toollauf plus Datei-/Hashprüfung
Prozess-/Neustartverhalten → Subprozess-/Lifecycle-Test
installierte API           → statischer Runtime-Check gegen die Umgebung
```

Jede höhere Ebene darf durch niedrigere Tests ergänzt, aber nicht durch sie
ersetzt werden, wenn der Fehler am Übergang oder Endzustand liegt.

## Nicht ausreichende Beweise

- Button oder Menü existiert.
- Callback wurde einmal aufgerufen.
- Mock akzeptierte ein Attribut.
- Interner Zustand entspricht dem Sollwert, ohne Zielobjektprüfung.
- Datei existiert, ohne Inhalt, Größe oder Format zu prüfen.
- Log enthält eine Erfolgsmeldung, ohne Nebenwirkung zu prüfen.
- Ein einzelner erfolgreicher Lauf ohne Fehler-, Wiederholungs- und
  Neustartpfad.
