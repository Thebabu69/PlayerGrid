# Verifikationsmatrix für sichtbare und persistente Abläufe

Diese Matrix ist die verbindliche Ergänzung zu
`docs/active/REVIEW_PROMPT_STRICT.md`. Ein Test darf nicht nur die Existenz
eines Buttons, Endpunkts oder Callbacks prüfen. Für jeden Eintrag müssen
Benutzereingabe, Zwischenzustand, tatsächliche Weitergabe und sichtbarer bzw.
persistenter Endzustand nachgewiesen werden.

## Bisher beobachtete Fehlerklassen

Die folgenden Einträge sind eine Startmenge aus den bisher gemeldeten
Roomcards-Beobachtungen, keine vollständige Fehlerliste und keine
Abschlusscheckliste. Jeder Eintrag kann weitere Varianten und neue
Fehlerursachen aufdecken.

| ID    | Ablauf                    | Erforderlicher Nachweis                                                                                              | Testebene                            |
| ----- | ------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------------------------ |
| RC-01 | Filtermodus `AND`/`OR`    | Gleiche Testdaten; `AND` ist Schnittmenge, `OR` Vereinigungsmenge, `AND` darf nicht mehr Ergebnisse liefern als `OR` | API + Playwright                     |
| RC-02 | Mehrere Tags nacheinander | Lokale Liste reagiert sofort; ältere Antworten dürfen neuere Filter nicht überschreiben                              | Playwright mit verzögerten Antworten |
| RC-03 | Tag-Auswahl beim Start    | Leerer bzw. gespeicherter Filter wird bewusst unterschieden; sichtbare Chip-Auswahl entspricht dem Request           | Playwright + Persistenz              |
| RC-04 | Stichwortsuche            | Suche in den vereinbarten Feldern (mindestens Beschreibung/Betreff und Benutzername); Tagsuche bleibt getrennt       | API + Playwright                     |
| RC-05 | Filterreaktion            | Tag an/abwählen aktualisiert sofort; 30-Sekunden-Refresh ist nur Hintergrundaktualisierung                           | Playwright mit kontrollierter API    |
| RC-06 | Favoritenstern            | Klick sendet Request, Antwort wird persistiert, Stern/Karte/Tab ändern sich sichtbar                                 | Playwright                           |
| RC-07 | Beschreibung mit HTML     | Rohes `href` erscheint nicht als sichtbarer Text; erlaubte Links werden sicher dargestellt oder bereinigt            | Playwright                           |
| RC-08 | Hover-Preview             | Hover erzeugt konkrete Preview-Anfrage und sichtbares Preview-Element; kein Laden vor Hover                          | Playwright + Netzwerkprüfung         |
| RC-09 | Play auf freien Room      | Ein Klick führt über Request und Callback bis zu `add_sources()` und einer sichtbaren Playerkarte                    | API + Player-Integration             |
| RC-10 | Doppelklick/Reservierung  | Reservierung entsteht erst kontrolliert; fehlgeschlagener Handoff gibt sie frei und blockiert keinen späteren Start  | API + Integration                    |
| RC-11 | Persistente Downloadliste | Löschen → Speichern → Neustart/Neuaufbau; gelöschte Einträge werden nicht wiederhergestellt                          | pytest + Prozess-/Persistenztest     |

## Strukturelle Fehlerklassen

Die RC-Einträge sind zusätzlich nach ihrer wiederkehrenden Ablaufstruktur
geordnet. Diese Zuordnung ist wichtiger als die konkrete Oberfläche: Ein neuer
Button, Dialog oder Worker wird gegen dieselben Klassen geprüft, auch wenn er
mit Roomcards nichts zu tun hat. Ein Befund darf mehrere Klassen haben, wenn
z. B. ein fehlender Callback anschließend einen falschen Persistenzzustand
erzeugt.

| Klasse                             | Fehlerstruktur                                                                                                           | Zugeordnete Fälle                 | Erkennungsnachweis                                                                                                          |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | --------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| **A: Verdrahtung/Dispatch**        | Sichtbares Element ruft keinen Handler, die falsche Funktion oder die falschen Argumente auf                             | RC-06, RC-08, RC-09, RC-10        | Echtes Ereignis auslösen; Handler/Request/Callback mit konkreten Argumenten beobachten                                      |
| **B: Zustandsübergang**            | Handler läuft, aber lokaler Zustand, Anzeige oder reservierter Status wird nicht korrekt geändert bzw. zurückgesetzt     | RC-02, RC-05, RC-06, RC-09, RC-10 | Zustand vor/nach Erfolg, Fehler und Wiederholung vergleichen; sichtbaren Endzustand prüfen                                  |
| **C: Datenvertrag/Transformation** | Eingabe wird falsch normalisiert, vermischt, überschrieben oder mit falschem Such-/Filtermodell weitergegeben            | RC-01, RC-03, RC-04, RC-07        | Kontrollierte Eingabedaten; Request-Payload und Ergebnisrelation exakt prüfen                                               |
| **D: Asynchronität/Kausalität**    | Veraltete, verspätete oder parallele Antworten überschreiben den aktuelleren Benutzerentscheid                           | RC-02, RC-05, RC-08, RC-10        | Antworten absichtlich vertauschen/verzögern; nur die letzte gültige Aktion darf den Endzustand bestimmen                    |
| **E: Persistenz/Lebenszyklus**     | Einstellung oder Löschung wird nicht gespeichert, beim Start zurückgesetzt oder beim Neuaufbau wieder überschrieben      | RC-03, RC-06, RC-11               | Speichern → Prozess/Seite neu starten → Zustand erneut laden und mit der gespeicherten Wahrheit vergleichen                 |
| **F: Darstellung/Endzustand**      | Backend oder interne Funktion arbeitet, aber der Benutzer sieht keinen, einen falschen oder unsicheren Zustand           | RC-06, RC-07, RC-08, RC-09        | Nicht nur interne Werte prüfen: Text, Klassen, Karten, Tabs, Lade-/Fehler-/Leerzustände und sichere HTML-Darstellung prüfen |
| **G: Integration/Lifecycle**       | Einzelteile funktionieren isoliert, aber die vollständige Kette, ein Prozessstart/-ende oder ein Wiederholungsfall nicht | RC-09, RC-10, RC-11               | UI → API → Callback → Player/Worker → sichtbarer/persistenter Endzustand inklusive Neustart und Fehlerpfad prüfen           |

## Zuordnung der zurückliegenden PlayerGrid-Befunde

Die früher gemeldeten Beispiele werden nicht als einzelne Sondertests
behandelt. Sie werden auf dieselben strukturellen Prüfungen abgebildet:

| Befund                                   | Primärklassen          | Erforderliche Kette                                                                                                    |
| ---------------------------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Ton/Mute wirkungslos                     | A, B, C, F             | UI-Ereignis → berechneter Lautstärkewert → `Video(volume, muted)` bzw. Laufzeitänderung → Icon/Playerzustand → Rebuild |
| Download startet nicht oder falscher Typ | A, C, F, G             | Aktion → normalisierte Quelle → Download-Strategie → Workerargumente → Prozess/Exitcode → Datei und Status             |
| Auto-Aufnahmefehler bleibt unsichtbar    | B, F, G                | Start → Worker → Fehler/Exitcode → Status/Fehleranzeige → kein falscher Erfolgszustand                                 |
| Roomcards-Play ohne sichtbaren Player    | A, B, F, G             | Klick → Requestpayload → Callback → `add_sources()` → Playerkarte/aktive Markierung                                    |
| Filter springt auf alte Ergebnisse       | B, D, C                | Eingabe → Request-ID → absichtlich vertauschte Antworten → nur neueste Antwort rendert                                 |
| Favorit reagiert nicht dauerhaft         | A, B, E, F             | Klick → POST-Payload → gespeicherter Datensatz → Stern und Favoritentab → Neustart                                     |
| Gelöschte Einträge erscheinen wieder     | B, E, G                | Löschen → Speicheroperation → Neuaufbau/Neustart → Eintrag bleibt entfernt                                             |
| HTML/`href` wird falsch dargestellt      | C, F, Fehlerbehandlung | Rohdaten → sichere Normalisierung → sichtbarer Text/Link ohne Rohmarkup                                                |
| Roomcards-Prozess bleibt nach App-Ende   | G, Prozess-/Lifecycle  | Start → PID/Port → Haupt-App-Ende → Prozessende/Portfreigabe → sauberer Neustart                                       |

Die Tabelle ist eine Nachweismatrix, keine Behauptung, dass jeder Befund bereits
behoben ist. Ein Eintrag bleibt offen, bis seine Checkpoints und eine
fehlschlagende Gegenprobe ausführbar vorliegen.

### Wiederverwendbarer Prüfablauf je Klasse

Für jede neue interaktive Funktion wird mindestens dieser Ablauf verlangt:

```text
1. Eingabe und Anfangszustand festhalten
2. Ereignis echt auslösen (Klick, Änderung, Start, Löschen ...)
3. richtige Funktion/Argumente oder Request-Payload nachweisen
4. Zwischenzustand und Fehlerpfad prüfen
5. Erfolg sichtbar bzw. persistent nachweisen
6. Wiederholung, Rücksetzung und Neustart prüfen
7. Antwortreihenfolge und ungültige Eingaben variieren, falls asynchron
```

Damit werden auch „Funktion wird falsch oder gar nicht aufgerufen“,
„Einstellung wird zurückgesetzt/überschrieben“ und „interner Erfolg ohne
sichtbare Wirkung“ als dieselbe prüfbare Struktur erkannt, statt nur als
einzelne bekannte Roomcards-Bugs.

Externe Providerfälle wie ein echter Pornhub-Stream und ein echter
Chaturbate-503 sind zusätzliche offene Grenzen. Lokal muss trotzdem geprüft
werden, dass Fehler verständlich angezeigt werden, alte gültige Daten geschützt
bleiben und kein falscher Erfolgszustand entsteht.

## Systematische Suche nach weiteren Fehlern

Nach der Bearbeitung der bekannten Fälle werden dieselben Abläufe zusätzlich
gegen diese unabhängigen Grenzflächen geprüft:

- **Eingaben:** leer, ungültig, doppelt, Groß-/Kleinschreibung, Sonderzeichen,
  sehr lange Werte, schnelle Wiederholung und Abbruch während des Ladens.
- **Zustände:** Erststart, gespeicherter Zustand, leerer Zustand, veralteter
  Zustand, Fehlerzustand, Wiederholung nach Erfolg und Wiederholung nach
  Fehlschlag.
- **Asynchronität:** Antworten in falscher Reihenfolge, langsame Antworten,
  Timeout, 4xx/5xx, parallele Klicks und erneuter Start vor Abschluss.
- **Lebenszyklus:** App-/Browserstart, App-/Prozessende, Neustart, Portbelegung,
  Kindprozesse, doppelte Registrierung und Cleanup.
- **Persistenz:** Speichern, Löschen, Neuaufbau, Neustart, Migration und
  Trennung von aktiven, behaltenen und gelöschten Einträgen.
- **Darstellung:** sichtbarer Text, HTML/Links, Bilder, Lade-/Leer-/Fehlerstatus,
  Fokus, Hover, Klickfläche und tatsächlicher Widget-/DOM-Zustand.
- **Ketten:** Eingabe → Normalisierung → Request/Callback → Zustandsänderung →
  Prozess/Widget → sichtbarer oder persistenter Endzustand.

Ein grüner Test für einen bekannten Fall schließt keine Variante dieser
Dimensionen aus. Neue Befunde werden als eigene Matrixeinträge ergänzt und
nicht nur als Unterpunkt eines bestehenden Tests versteckt.

## Allgemeiner Funktions- und Interaktionsvertrag

Der Vertrag gilt nicht nur für Roomcards und nicht nur für Buttons. Vor jedem
Abschluss wird eine Aktionsinventur der betroffenen Oberfläche bzw. Funktion
erstellt. Sie umfasst mindestens:

- Buttons, Menüs, Tabs, Links, Karten, Tastaturaktionen und Doppelklicks
- Eingabefelder, Auswahlfelder, Slider und Checkboxen
- automatische Refreshes, Timer, Workerstarts und Prozessübergänge
- Audio-/Videoaktionen (Ton, Lautstärke, Mute, Wiedergabe, Pause)
- Download-/Aufnahmeaktionen einschließlich Dateipfad und Ergebnisdatei
- Einstellungen einschließlich Laden, Ändern, Speichern, Neustart und Löschen
- Fehler-, Abbruch-, Wiederholungs- und Cleanup-Pfade

Für **jede** inventarisierte Aktion wird mindestens ein echter Browser-,
Widget-, Prozess- oder Dateisystemtest verlangt:

```text
Eingabe/Ereignis → richtige Funktion und Argumente
→ Request/Callback/Worker → Zwischenzustand
→ sichtbarer, hörbarer, prozessualer oder persistenter Endzustand
```

Eine Existenzprüfung wie „Button ist im DOM“ oder „Funktion wurde einmal
aufgerufen“ ist ausdrücklich unzureichend. Bei Requests muss der Test auf den
konkreten Endpoint und Payload warten; bei lokalen Aktionen muss er die
konkrete Widget-/Datei-/Audiowirkung prüfen. Einstellungen müssen nach
Speichern, Neuaufbau und Neustart erneut gelesen werden. Entfernt oder
vertauscht man Handler, Argument, Rücksetzung oder Speicherschritt absichtlich,
muss mindestens eine passende Gegenprobe rot werden (Mutation-Gegenprobe).

Der Roomcards-Test `jeder sichtbare interaktive Control ...` ist deshalb nur
eine konkrete Ausprägung dieses allgemeinen Vertrags, nicht dessen vollständige
Umsetzung für das Projekt. Für Ton, Downloads, Aufnahmen, Player-Steuerung und
alle übrigen Flet-Flächen sind entsprechende Aktionsinventare und
End-to-End-Ketten noch separat abzuschließen.

Der projektübergreifende Ablauf, die Evidenzstruktur und die Regeln gegen die
Mock-Falle stehen in
`docs\active\REUSABLE_VERIFICATION_PLAYBOOK.md`. Diese Matrix enthält die
PlayerGrid-Zuordnung; der Leitfaden definiert das übertragbare Verfahren.

## Red-before-Green und Abschlusskriterien

Für jeden Eintrag werden gespeichert:

```text
Red-Gegenprobe
Fix/Gegenbeweis
Green-Gegenprobe
Rest-Risiko
```

Ein Eintrag gilt erst als abgeschlossen, wenn nicht nur ein Endwert stimmt,
sondern auch die relevante Zwischenkette und die sichtbare Wirkung geprüft
wurden. Bei UI-Änderungen ist Playwright oder ein gleichwertiger echter
Widget-/DOM-Test erforderlich.

## Agentenrollen

Spezialisierte Agents können die Arbeit sinnvoll aufteilen, aber keiner darf
den Erfolg eines anderen durch eine bloße textliche Bewertung bestätigen:

- **Reproducer**: erstellt eine isolierte Red-Gegenprobe.
- **Implementer**: behebt nur die reproduzierte Ursache.
- **Integration verifier**: prüft die vollständige Kette einschließlich
  Prozesslebenszyklus, Neustart und Persistenz.
- **Independent reviewer**: prüft Diff, Testausgaben und Rest-Risiken und darf
  nur auf ausführbare Evidenz verweisen.

Für kleine Änderungen ist ein einzelner direkter Ablauf vorzuziehen. Agents
werden nur mit klar abgegrenztem Auftrag und vorhandener Testevidenz eingesetzt.
