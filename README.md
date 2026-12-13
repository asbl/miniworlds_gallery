# miniworlds Galerie

Die Beispiel-Repositories aus [asbl/miniworlds_examples](https://github.com/asbl/miniworlds_examples) liegen als Submodule unter `examples/<kategorie>/<name>`.
Die `gallery.json` ist der Katalog für den Import in die Galerie auf gallery.miniworlds.opencoding.de.

Processing teilt ein gemeinsames Submodul. Pro Skizze gibt es einen eigenen Katalogeintrag mit `repo_path` und dem Tag `objects_first`. Änderungen an den Beispielen und am Kataloggenerator gehören ins Quellrepository.

Der Katalog enthält Kurzbeschreibungen, Themen, Schwierigkeitsstufen und Lizenzangaben. Hinweise zu Drittmedien stehen in den Lizenzdateien der einzelnen Beispiele.

## Katalog prüfen

`gallery.json` wird im Quellrepository erzeugt und hier nur geprüft, nie von Hand geändert. Der Vertrag steht in [`schema/gallery.schema.json`](schema/gallery.schema.json); die Grenzen darin entsprechen dem, was der Import in der Galerie beim Einlesen zulässt.

```sh
python3 scripts/validate_catalog.py            # Aufbau, Pins, ausgecheckte Beispiele
python3 scripts/validate_catalog.py --no-fs    # ohne Submodule (schnell, für frische Klone)
python3 scripts/validate_catalog.py --schema   # zusätzlich gegen das JSON-Schema
```

Geprüft werden Pflichtfelder und Muster, die Eindeutigkeit von Namen und Slugs, die Budgets des Consumers (500 Einträge, 1 MB) sowie die Bindung an dieses Repository: jeder Katalogeintrag muss auf einen Gitlink mit demselben Commit zeigen, und jeder Gitlink muss in `.gitmodules` stehen. Fehlt dort ein Eintrag, bricht `git clone --recurse-submodules` ab — deshalb ist das ein Fehler und keine Warnung.

Der Workflow [`.github/workflows/validate.yml`](.github/workflows/validate.yml) führt diese Prüfungen bei jedem Push auf `main` und bei Pull Requests aus. Der Publisher in `miniworlds_examples` erzeugt die Gitlinks, `.gitmodules` und den Katalog gemeinsam.

## Programmierstile vergleichen

Das optionale Top-Level-Feld `compare` beschreibt Paare aus einem Objects-First-
und einem Classes-First-Eintrag mit Leitfragen, Aufgaben und Erklärungen. Pro Seite
wird nur ein Code-Anker (`file`, `symbol`, optional `decorator`/`class`) gespeichert,
nie Quelltext; Schema und Validator prüfen eindeutige IDs, vorhandene Slugs, die
Kategorien, gültige Pfade und ein Größenbudget. Der Erzeuger ist
`scripts/split_examples.py` in `miniworlds_examples` (`scripts/compare.json`), das
die Anker per AST auflöst. Siehe [docs/stilvergleich.md](docs/stilvergleich.md).

## Lernmaterial veröffentlichen

1. Zuerst dieses Schema und den Validator ausrollen. Das optionale Feld `learning` enthält Art, Bedienung und drei Aufgaben (leicht, mittel, schwer). `trail` und `step` sind nur zusammen gültig. Schritte beginnen bei 1 und dürfen weder fehlen noch doppelt vorkommen.
2. Backend nach Sicherung von Datenbank und Medien aktualisieren. Die Migration ergänzt `gallery_entries.catalog_data`. Alte Kataloge bleiben lesbar.
3. In `miniworlds_examples` die Inhalte in `scripts/learning.json` pflegen, Generator testen und wie bisher einen Release-Tag veröffentlichen. Der Publisher erzeugt die neue `gallery.json` automatisch. Die Katalogprüfung abwarten.
4. Im Lehrerbereich mit dem Konto der bisherigen Importe **Galerie → Aus dem GitHub-Katalog hinzufügen → Katalog abgleichen** wählen. Änderungen prüfen und erst dann **Änderungen veröffentlichen**. Der Abgleich bewahrt eigene Texte, Cover, Empfehlungen, fremde Einträge und ausgeblendete Projekte. Die alte Processing-Sammelkarte verschwindet nach vollständiger Veröffentlichung ihrer Skizzen. Nach einem Teilfehler Vorschau neu laden und wiederholen.
5. Den separaten Workflow [Live-Galerie prüfen](.github/workflows/live.yml) nach dem Abgleich erneut starten. Er liest nur öffentliche Daten. Ein roter Live-Abgleich direkt nach dem Tag bedeutet nicht zwingend einen fehlerhaften Katalog: Veröffentlichungen sind absichtlich nicht automatisch freigegeben.

## Live-Prüfung

```sh
python3 scripts/check_live.py
python3 -m pip install playwright
python3 -m playwright install chromium
python3 scripts/check_live.py --browser --slug miniworlds-ex-objects-first-drawing
python3 scripts/check_live.py --browser
```

Der Vergleich meldet fehlende Beispiele, abweichende Pins und Metadaten sowie fehlende Vorschau-, Player- und Editor-Links. Gewollte redaktionelle Abweichungen werden ebenfalls gemeldet, aber nie überschrieben. `--base` und `--catalog` erlauben einen anderen Galerieserver und Katalog. Der Browserlauf startet jedes verfügbare Katalogprojekt in einem eigenen Chromium-Kontext, prüft sichtbare Welt oder Konsolenausgabe, Vorschaubild, ZIP und Medien und importiert das Projekt in den Editor. Er prüft keine vollständigen Spielabläufe. Keine Zugangsdaten erforderlich.

Bei Katalogänderungen auf `main` läuft zuerst der Vergleich und bei Übereinstimmung der Browserlauf. Montags und auf manuellen Aufruf startet der Browserlauf auch bei Abweichungen. Die Prüfung veröffentlicht nichts und ändert keine Schülerprojekte.

## Nächster Schritt

[Plan für den Stilvergleich Objects First / Classes First](docs/stilvergleich.md) – noch nicht implementiert.

