# Punkt 7 · Objects First und Classes First vergleichen

**Status:** Arbeitspaket 2 (Zuordnung im Quellrepository + Katalogformat) umgesetzt: `scripts/compare.json` in `miniworlds_examples` (Paar `flappy`, drei Fragen), AST-Auflösung der Anker im Generator, optionales `compare`-Feld in `schema/gallery.schema.json` und `scripts/validate_catalog.py`. Offen: Arbeitspakete 1 (UI/Didaktik), 3 (Backend), 4 (Galerie/Editor), 5 (Abnahme). Voraussetzung erfüllt: Katalog, Live-Abgleich und beide Flappy-Varianten sind veröffentlicht und im Player lauffähig.

## Ziel und Abgrenzung

Eine Schülerin soll nach dem Vergleich zeigen können, wo in beiden Varianten ein Objekt entsteht, wo sein Zustand liegt und wie dieselbe Eingabe eine Reaktion auslöst. Die Ansicht soll auch erklären, wann eine eigene Klasse hilft. Es geht nicht darum, eine Variante als grundsätzlich besser darzustellen.

Der erste Release zeigt ausgewählte, zusammengehörige Codeausschnitte. Kein automatischer Quelltext-Diff, keine Umwandlung von Projekten, kein zweiter Editor und keine zwei parallel laufenden Python-Instanzen. Beide Programme bleiben einzeln start- und bearbeitbar. Die bestehende Klassenansicht im Editor reicht zunächst für UML.

## Pilot und Reihenfolge

| Paar | Leitfrage | Besonderheit |
| --- | --- | --- |
| Flappy | Wie reagiert die Figur auf die Leertaste? | Eine Datei gegenüber `Bird`, `Pipe` und `MyWorld`. Anschluss an den bestehenden Lernpfad. |
| Asteroids | Wo wird das Verhalten vieler gleichartiger Objekte definiert? | Erzeugung und wiederverwendbare Methoden vergleichen. |
| RPG | Wie hängen Bewegung, Gegenstände und Räume zusammen? | Nur `rpg.py` als Einstieg der Objektvariante benutzen; zusätzliche Raumwechsel-Demos nicht verwechseln. |
| Crazy Machines | Wie werden aus Interaktionen mehrere Level? | Stark unterschiedliche Umfänge. Nur ein klar abgegrenztes Teilproblem gegenüberstellen. |

**Pilotablauf:** Auf beiden Flappy-Karten führt „Programmierstile vergleichen“ zur gleichen Seite. Die erste Leitfrage zeigt `@bird.register` und `on_key_down_space` aus `flappy_objects_based.py` neben `Bird.on_key_down_space` aus `classes/Bird.py`. Die Lernenden sagen zunächst voraus, welche Stelle die Sprunghöhe steuert. Danach ändern sie sie in einer eigenen Kopie und testen ihre Vermutung. Anschließend folgen Objekterzeugung und Kollision. Unterschiedliche Startwerte, Physikaufrufe und das Verhalten nach Kollisionen ausdrücklich erklären: Diese Unterschiede sind nicht automatisch Folgen des Programmierstils.

## Arbeitspakete

### 1. Didaktik und Prototyp · 1–2 Tage

- Pro Leitfrage eine Beobachtung, eine konkrete Codeaufgabe und eine ausklappbare Erklärung verfassen. Für Flappy zunächst genau drei Fragen.
- Auf einem breiten Bildschirm zwei beschriftete Spalten, auf dem Smartphone zwei Umschalter mit gleicher Leitfrage und erhaltenem Lesefortschritt. Per Tastatur bedienbar, kein Vergleich allein durch Farben.
- Mit einer Lehrkraft prüfen: Sind beide Ausschnitte ohne Kenntnis der übrigen Projektstruktur verständlich? Erst dann den Datenvertrag festlegen.

### 2. Zuordnung im Quellrepository · 1–2 Tage

- `miniworlds_examples`: Paare redaktionell über eine stabile Paar-ID und zwei explizite Katalognamen pflegen, niemals anhand gleicher Titel erraten. Für jede Frage eine stabile ID, Text, Erklärung, Aufgabe und pro Seite einen Anker aus relativem Dateipfad, Symbol und ggf. Decorator oder Klasse definieren.
- Im Generator die Anker gegen die Dateien des gewählten Releases auflösen. Python-AST statt fester Zeilennummern verwenden, Decorators einschließen. Mehrdeutige oder fehlende Anker müssen den Test stoppen. Die Objektvariante kann mehrere gleichnamige registrierte Funktionen enthalten.
- `miniworlds_gallery`: optionales, versioniertes Vergleichsformat in Schema und Validator aufnehmen. Prüfen: eindeutige Paar- und Fragen-IDs, zwei verschiedene existierende Slugs, korrekte Kategorien, eindeutige Anker, gültige Pfade und Größenbudget. Keine Quelltextkopien im Katalog.

### 3. Backend und Versionsbindung · 2–3 Tage

- Das Backend speichert die Zuordnung beim Katalogabgleich inklusive beider erwarteter Commit-IDs. Bei einem Teilimport bleibt der Vergleich bis zum vollständigen passenden Stand unsichtbar.
- Ein öffentlicher Lese-Endpunkt liefert nur die erlaubten Ausschnitte aus den **veröffentlichten Snapshots**, nie aus GitHub-HEAD oder vom Dateisystem. Keine frei wählbaren Dateipfade. Quelltext als Text darstellen, nie ausführen oder als HTML rendern.
- Bei verstecktem, widerrufenem, fehlendem oder veraltetem Partner keine Ausschnitte ausliefern. Bestehende Projektlinks bleiben funktionsfähig. Caching darf eine Sperrung nicht umgehen.

### 4. Galerie und Editorübergang · 2–3 Tage

- Vergleichslink von Karte und Player, teilbare URL mit Paar und Frage, Zurück-Link zum Lernpfad. Aktuellen Schritt vorlesen lassen, Fokus bei Fragenwechsel sinnvoll setzen.
- Pro Variante Dateiname, Symbol, persönlicher Arbeitsauftrag sowie „Starten“ und „Eigene Kopie öffnen“ anzeigen. Bestehende Player- und ZIP-Links verwenden. Prüfen, dass unterschiedliche Varianten mit gleichem Titel als getrennte Projekte geöffnet werden.
- Erst nach dem Pilot entscheiden, ob ein direkter Sprung zur Klasse im Editor oder ein eingebettetes UML-Diagramm nötig ist. Dafür noch keine Editor-API einführen.

### 5. Abnahme und Erweiterung · 1–2 Tage für den Pilot

- Generator: vertauschte Varianten, doppelte Funktionsnamen, geänderte Dateipfade und alte Releases testen. Backend: nicht passende Pins, versteckte Partner, widerrufene Snapshots, Teilimporte und erneuten Sync testen.
- Browser: Einstieg von beiden Karten, Direktlink zu Frage 2, Zurück/Vorwärts, Tastatur, 360 px und Desktop, beide Editorimporte ohne Überschreiben des ersten Projekts prüfen.
- Unterrichtstest: Können Lernende in beiden Varianten die Eingabemethode finden, die Aufgabe lösen und einen konkreten Grund für eine eigene Klasse nennen? Unklare Stellen vor der Übernahme weiterer Paare überarbeiten.
- Freigabe zunächst nur für Flappy. Danach jedes weitere Paar separat redaktionell abnehmen. Bei Problemen die Zuordnung deaktivieren, nicht die Projekte entfernen.

**Aufwandsschätzung:** 7–12 Entwicklungstage für den Pilot einschließlich Tests, danach etwa 1–2 Tage je weiterem Paar abhängig von der inhaltlichen Vergleichbarkeit. Unterrichtstermine und optionale Editor-Erweiterungen kommen hinzu.
