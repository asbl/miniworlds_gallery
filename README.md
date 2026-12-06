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

Der Workflow [`.github/workflows/validate.yml`](.github/workflows/validate.yml) führt diese Prüfungen bei jedem Push auf `main` und bei Pull Requests aus. Wird er rot, weil ein Gitlink in `.gitmodules` fehlt, stammt der Commit aus dem Publish-Lauf von `miniworlds_examples`: dort schreibt `publish_gallery` nur Gitlinks und `gallery.json`, aber keine `.gitmodules`.

