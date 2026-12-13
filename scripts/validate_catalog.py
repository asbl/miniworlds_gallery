#!/usr/bin/env python3
"""Prüft gallery.json und die Submodul-Pins dieses Repositories.

Der Katalog ist ein generiertes Artefakt (scripts/split_examples.py in
miniworlds_examples); hier wird nur geprüft, nie geschrieben.

Gepflegt werden vier Bereiche:

1. Aufbau: Pflichtfelder, Typen, Muster und Längen wie im Vertrag
   (schema/gallery.schema.json) und in den Grenzen des Consumers
   (miniworlds-editor-backend, app/gallery_import.py).
2. Eindeutigkeit: Namen, Slugs, (path, repo_path) und gleiche Pins je Submodul.
3. Konsistenz zum Repository: jeder Katalogeintrag zeigt auf einen Gitlink mit
   demselben Commit, und jeder Gitlink steht in .gitmodules. Ein Gitlink ohne
   .gitmodules-Eintrag macht `git clone --recurse-submodules` unmöglich.
4. Dateisystem: die Submodule sind ausgecheckt und enthalten die Beispiele
   (nur ohne --no-fs, weil ausgecheckte Submodule benötigt werden).

Beispiel:
    python3 scripts/validate_catalog.py            # alles prüfen
    python3 scripts/validate_catalog.py --no-fs    # nur Katalog und Pins
    python3 scripts/validate_catalog.py --schema   # zusätzlich gegen JSON-Schema
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Grenzen des Consumers: fetch_catalog() liest höchstens 1_000_001 Bytes und
# bricht bei mehr als 500 Einträgen den gesamten Katalog ab.
MAX_CATALOG_BYTES = 1_000_000
MAX_ENTRIES = 500
BYTES_WARN_RATIO = 0.8
ENTRIES_WARN_RATIO = 0.9

# Kürzungen, die der Consumer beim Einlesen anwendet.
MAX_LENGTHS = {
    "name": 120,
    "title": 200,
    "category": 64,
    "path": 255,
    "description": 2000,
    "license": 64,
    "repo_path": 255,
    "tag": 32,
}

PATTERNS = {
    "name": re.compile(r"[a-z0-9]+(-[a-z0-9]+)*"),
    "category": re.compile(r"[a-z0-9_]+"),
    "path": re.compile(r"examples/[a-z0-9_]+/[a-z0-9_]+"),
    "repo_url": re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git"),
    "commit": re.compile(r"[0-9a-f]{40}"),
    "tag": re.compile(r"[a-z0-9]+(_[a-z0-9]+)*"),
}

REQUIRED_ENTRY_KEYS = (
    "name",
    "title",
    "category",
    "path",
    "repo_url",
    "commit",
    "license",
    "description",
    "tags",
)
OPTIONAL_ENTRY_KEYS = ("repo_path", "learning")
REQUIRED_TOP_KEYS = ("generated_by", "source", "source_commit", "examples")
OPTIONAL_TOP_KEYS = ("compare",)
MAX_COMPARE_BYTES = 65536
IDENT_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DOTTED_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")

DIFFICULTY_TAGS = {"leicht", "mittel", "schwer"}
KNOWN_LICENSES = {"MIT", "CC-BY-NC-4.0", "CC-BY-SA-4.0", "CC0-1.0", "Apache-2.0", "GPL-3.0-or-later"}

# Muss zu app/gallery_import.py:slugify() im Consumer passen, weil die Galerie
# Einträge über diesen Slug wiedererkennt.
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,59}$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def print(self) -> None:
        for message in self.warnings:
            print(f"warn:  {message}")
        for message in self.errors:
            print(f"error: {message}")


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:60] if SLUG_RE.match(slug) and len(slug) >= 3 else ""


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} fehlgeschlagen: {(proc.stderr or proc.stdout).strip()[:300]}")
    return proc.stdout


def gitlinks(repo: Path) -> dict[str, str]:
    """Pfad -> Commit der eingetragenen Submodule im HEAD-Commit."""
    result: dict[str, str] = {}
    for record in git(repo, "ls-tree", "-r", "-z", "HEAD").split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        mode, otype, sha = meta.split()
        if otype == "commit" and mode == "160000":
            result[path] = sha
    return result


def gitmodules(repo: Path) -> dict[str, str]:
    """Pfad -> URL aus .gitmodules."""
    path = repo / ".gitmodules"
    if not path.is_file():
        return {}
    sections: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped[0] in "#;":
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            current = {}
            sections.append(current)
            continue
        key, separator, value = stripped.partition("=")
        if current is not None and separator:
            current[key.strip()] = value.strip()
    return {section["path"]: section.get("url", "") for section in sections if "path" in section}


def check_string(report: Report, value: object, key: str, where: str) -> str:
    if not isinstance(value, str):
        report.error(f"{where}: {key} ist kein Text")
        return ""
    if key in PATTERNS and not PATTERNS[key].fullmatch(value):
        report.error(f"{where}: {key} entspricht nicht dem Muster {PATTERNS[key].pattern}: {value!r}")
    limit = MAX_LENGTHS.get(key)
    if limit is not None and len(value) > limit:
        report.error(f"{where}: {key} ist länger als {limit} Zeichen ({len(value)}); der Consumer kürzt ab")
    if not value.strip():
        report.error(f"{where}: {key} ist leer")
    return value


def check_structure(report: Report, doc: dict) -> list[dict]:
    for key in REQUIRED_TOP_KEYS:
        if key not in doc:
            report.error(f"Katalog: Pflichtfeld {key} fehlt")
    for key in doc:
        if key not in REQUIRED_TOP_KEYS + OPTIONAL_TOP_KEYS:
            report.error(f"Katalog: unbekanntes Feld {key}; der Vertrag in schema/gallery.schema.json legt die Felder fest")
    check_string(report, doc.get("source_commit", ""), "commit", "Katalog/source_commit")
    check_string(report, doc.get("generated_by", ""), "title", "Katalog/generated_by")
    examples = doc.get("examples")
    if not isinstance(examples, list):
        report.error("Katalog: examples ist keine Liste")
        return []
    return examples


def check_budget(report: Report, catalog_path: Path, examples: list[dict]) -> None:
    size = catalog_path.stat().st_size
    if size > MAX_CATALOG_BYTES:
        report.error(
            f"Katalog: {size} Bytes; der Consumer lädt höchstens {MAX_CATALOG_BYTES} Bytes und verwirft den ganzen Katalog"
        )
    elif size > MAX_CATALOG_BYTES * BYTES_WARN_RATIO:
        report.warn(f"Katalog: {size} Bytes, nähert sich dem Consumer-Limit von {MAX_CATALOG_BYTES} Bytes")
    if len(examples) > MAX_ENTRIES:
        report.error(
            f"Katalog: {len(examples)} Einträge; der Consumer bricht oberhalb von {MAX_ENTRIES} ab"
        )
    elif len(examples) > MAX_ENTRIES * ENTRIES_WARN_RATIO:
        report.warn(f"Katalog: {len(examples)} Einträge, nähert sich dem Consumer-Limit von {MAX_ENTRIES}")


def check_entry(report: Report, entry: object, index: int) -> dict:
    where = f"examples[{index}]"
    if not isinstance(entry, dict):
        report.error(f"{where}: Eintrag ist kein Objekt")
        return {}
    name = entry.get("name")
    if isinstance(name, str):
        where = f"{name}"
    for key in REQUIRED_ENTRY_KEYS:
        if key not in entry:
            report.error(f"{where}: Pflichtfeld {key} fehlt")
    for key in entry:
        if key not in REQUIRED_ENTRY_KEYS + OPTIONAL_ENTRY_KEYS:
            report.error(f"{where}: unbekanntes Feld {key}; der Vertrag in schema/gallery.schema.json legt die Felder fest")
    for key in REQUIRED_ENTRY_KEYS + OPTIONAL_ENTRY_KEYS:
        if key in entry and key not in ("tags", "learning"):
            check_string(report, entry[key], key, where)
    tags = entry.get("tags")
    if isinstance(tags, list):
        if not tags:
            report.error(f"{where}: tags ist leer")
        if len(tags) > 12:
            report.error(f"{where}: mehr als 12 Tags ({len(tags)})")
        if len(set(tags)) != len(tags):
            report.error(f"{where}: doppelte Tags")
        for tag in tags:
            if isinstance(tag, str):
                check_string(report, tag, "tag", where)
            else:
                report.error(f"{where}: Tag ist kein Text: {tag!r}")
        difficulty = DIFFICULTY_TAGS.intersection(t for t in tags if isinstance(t, str))
        if len(difficulty) > 1:
            report.error(f"{where}: mehrere Schwierigkeits-Tags: {', '.join(sorted(difficulty))}")
        elif not difficulty:
            report.warn(f"{where}: kein Schwierigkeits-Tag (leicht, mittel oder schwer)")
    else:
        report.error(f"{where}: tags ist keine Liste")
    license_id = entry.get("license")
    if isinstance(license_id, str) and license_id not in KNOWN_LICENSES:
        report.warn(f"{where}: unbekannte Lizenzkennung {license_id!r}")
    return entry


def check_learning(report: Report, examples: list[dict]) -> None:
    trails: dict[str, list[int]] = {}
    for entry in examples:
        if "learning" not in entry:
            continue
        data = entry["learning"]
        name = entry.get("name")
        if not isinstance(data, dict):
            report.error(f"{name}: learning ist kein Objekt")
            continue
        if data.get("kind") not in ("spiel", "simulation", "zeichnung", "grundlagen") or data.get("control") not in ("maus", "tastatur", "beide", "keine"):
            report.error(f"{name}: ungültige Art oder Bedienung")
        tasks = data.get("challenges")
        if (not isinstance(tasks, list) or len(tasks) != 3 or not all(
                isinstance(text, str) and text.strip() and len(text) <= 240 for text in tasks) or len(set(tasks)) != 3):
            report.error(f"{name}: drei verschiedene Aufgaben erforderlich")
        if "trail" in data or "step" in data:
            trail, step = data.get("trail"), data.get("step")
            if not isinstance(trail, str) or not trail.strip() or len(trail) > 80 or type(step) is not int or not 1 <= step <= 500:
                report.error(f"{name}: ungültiger Lernpfad oder Schritt")
            else:
                trails.setdefault(trail, []).append(step)
    for trail, steps in trails.items():
        if sorted(steps) != list(range(1, len(steps) + 1)):
            report.error(f"{trail}: Schritte müssen bei 1 beginnen, eindeutig und lückenlos sein")


def check_compare(report: Report, doc: dict, entries: list[dict]) -> None:
    compare = doc.get("compare")
    if compare is None:
        return
    where = "compare"
    if not isinstance(compare, list) or not compare:
        report.error(f"{where}: muss eine nicht-leere Liste sein")
        return
    if len(json.dumps(compare, ensure_ascii=False).encode("utf-8")) > MAX_COMPARE_BYTES:
        report.error(f"{where}: größer als {MAX_COMPARE_BYTES} Bytes")
    names = {entry.get("name"): entry for entry in entries}
    pair_ids: set[str] = set()
    for pair in compare:
        if not isinstance(pair, dict):
            report.error(f"{where}: Paar ist kein Objekt")
            continue
        pid = pair.get("id")
        if not isinstance(pid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", pid or ""):
            report.error(f"{where}: ungültige Paar-ID {pid!r}")
        elif pid in pair_ids:
            report.error(f"{where}: doppelte Paar-ID {pid}")
        else:
            pair_ids.add(pid)
        entries_pair = pair.get("entries")
        if not (
            isinstance(entries_pair, list)
            and len(entries_pair) == 2
            and len(set(entries_pair)) == 2
            and all(isinstance(name, str) and name in names for name in entries_pair)
        ):
            report.error(f"{where}/{pid}: genau zwei verschiedene vorhandene Katalognamen erforderlich")
            entries_pair = None
        elif entries_pair is not None:
            categories = {names[name].get("category") for name in entries_pair}
            if categories != {"objects_first", "classes_first"}:
                report.error(f"{where}/{pid}: genau ein objects_first- und ein classes_first-Eintrag erforderlich")
        questions = pair.get("questions")
        if not isinstance(questions, list) or not questions:
            report.error(f"{where}/{pid}: questions fehlt oder ist leer")
            continue
        question_ids: set[str] = set()
        for question in questions:
            if not isinstance(question, dict):
                report.error(f"{where}/{pid}: Frage ist kein Objekt")
                continue
            qid = question.get("id")
            if not isinstance(qid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,80}", qid or ""):
                report.error(f"{where}/{pid}: ungültige Frage-ID {qid!r}")
            elif qid in question_ids:
                report.error(f"{where}/{pid}: doppelte Frage-ID {qid}")
            else:
                question_ids.add(qid)
            for field, limit in (("prompt", 240), ("task", 400), ("explanation", 1200)):
                text = question.get(field)
                if not isinstance(text, str) or not text.strip() or len(text) > limit:
                    report.error(f"{where}/{pid}/{qid}: {field} fehlt oder ist länger als {limit} Zeichen")
            sides = question.get("sides")
            if entries_pair is not None and (not isinstance(sides, dict) or set(sides) != set(entries_pair)):
                report.error(f"{where}/{pid}/{qid}: sides müssen genau beide Paar-Einträge abdecken")
                continue
            if not isinstance(sides, dict):
                continue
            for name, anchor in sides.items():
                awhere = f"{where}/{pid}/{qid}/{name}"
                if not isinstance(anchor, dict) or set(anchor) - {"file", "symbol", "decorator", "class"}:
                    report.error(f"{awhere}: Anker-Felder außerhalb von file/symbol/decorator/class")
                    continue
                file = anchor.get("file")
                parts = file.split("/") if isinstance(file, str) else []
                if (
                    not isinstance(file, str)
                    or not file.endswith(".py")
                    or file.startswith("/")
                    or "\\" in file
                    or ".." in parts
                    or ".git" in parts
                    or len(file) > 200
                ):
                    report.error(f"{awhere}: ungültiger Dateipfad {file!r}")
                symbol = anchor.get("symbol")
                if not isinstance(symbol, str) or not IDENT_PATTERN.match(symbol):
                    report.error(f"{awhere}: ungültiges Symbol {symbol!r}")
                klass = anchor.get("class")
                if klass is not None and (not isinstance(klass, str) or not IDENT_PATTERN.match(klass)):
                    report.error(f"{awhere}: ungültiger Klassenname {klass!r}")
                decorator = anchor.get("decorator")
                if decorator is not None and (not isinstance(decorator, str) or not DOTTED_PATTERN.match(decorator)):
                    report.error(f"{awhere}: ungültiger Decorator {decorator!r}")


def check_unique(report: Report, examples: list[dict]) -> None:
    names: dict[str, int] = {}
    slugs: dict[str, str] = {}
    keys: dict[tuple[str, str], str] = {}
    for entry in examples:
        name, path = entry.get("name"), entry.get("path")
        repo_path = entry.get("repo_path", "")
        if isinstance(name, str):
            names[name] = names.get(name, 0) + 1
            slug = slugify(name)
            if not slug:
                report.error(f"{name}: ergibt keinen gültigen Slug für die Galerie")
            elif slug in slugs and slugs[slug] != name:
                report.error(f"{name}: Slug {slug!r} ist bereits von {slugs[slug]} belegt")
            else:
                slugs[slug] = name
        if isinstance(path, str):
            key = (path, repo_path if isinstance(repo_path, str) else "")
            if key in keys and keys[key] != name:
                report.error(f"{name}: {path}/{key[1]} wird bereits von {keys[key]} importiert")
            keys[key] = str(name)
    for name, count in names.items():
        if count > 1:
            report.error(f"{name}: Name kommt {count}-mal vor")


def check_pins(report: Report, examples: list[dict], links: dict[str, str], modules: dict[str, str]) -> None:
    """Prüft je Submodul-Pfad, nicht je Eintrag: geteilte Repositories haben bis zu 63 Einträge."""
    pins: dict[str, dict[str, list[str]]] = {}
    urls: dict[str, set[str]] = {}
    for entry in examples:
        path = entry.get("path")
        if not isinstance(path, str):
            continue
        name = str(entry.get("name"))
        pins.setdefault(path, {}).setdefault(str(entry.get("commit")), []).append(name)
        urls.setdefault(path, set()).add(str(entry.get("repo_url")).rstrip("/"))
    for path in sorted(pins):
        commits = pins[path]
        names = [name for group in commits.values() for name in group]
        suffix = f" ({len(names)} Einträge)" if len(names) > 1 else f" ({names[0]})"
        if len(commits) > 1:
            report.error(f"{path}: Einträge pinnen verschiedene Commits{suffix}: {', '.join(sorted(commits))}")
        if len(urls[path]) > 1:
            report.error(f"{path}: Einträge nennen verschiedene repo_url-Werte{suffix}: {', '.join(sorted(urls[path]))}")
        if path not in links:
            report.error(f"{path}: kein Submodul in diesem Commit, aber im Katalog{suffix}")
        for commit in commits:
            if path in links and links[path] != commit:
                report.error(
                    f"{path}: Katalog pinnt {commit}, der Gitlink zeigt auf {links[path]}{suffix}"
                )
        if path not in modules:
            report.error(
                f"{path}: fehlt in .gitmodules; git clone --recurse-submodules bricht deshalb ab{suffix}"
            )
        elif len(urls[path]) == 1 and modules[path].rstrip("/") != next(iter(urls[path])):
            report.error(
                f"{path}: .gitmodules nennt {modules[path]}, der Katalog {next(iter(urls[path]))}"
            )
    for path in sorted(set(links) - set(pins)):
        report.warn(f"{path}: Gitlink ohne Katalogeintrag (nur zulässig, wenn er bewusst behalten wird)")
    for path in sorted(set(modules) - set(pins)):
        report.error(f"{path}: Eintrag in .gitmodules ohne Gitlink und ohne Katalogeintrag; der Eintrag ist verwaist")


def check_files(report: Report, repo: Path, examples: list[dict]) -> None:
    for entry in examples:
        path = entry.get("path")
        if not isinstance(path, str):
            continue
        name = entry.get("name")
        directory = repo / path
        if not directory.is_dir():
            report.error(f"{name}: Verzeichnis {path} fehlt (Submodule nicht initialisiert?)")
            continue
        if not any(directory.iterdir()):
            report.error(f"{name}: {path} ist leer, das Submodul ist nicht ausgecheckt")
            continue
        repo_path = entry.get("repo_path")
        if isinstance(repo_path, str) and repo_path:
            segments = repo_path.split("/")
            if any(segment in ("", ".", "..", ".git") for segment in segments):
                report.error(f"{name}: repo_path {repo_path!r} enthält ein unzulässiges Segment")
                continue
            target = directory / repo_path
            if not target.exists():
                report.error(f"{name}: repo_path {repo_path!r} fehlt in {path}")
            elif repo_path.endswith(".py") and not target.is_file():
                report.error(f"{name}: repo_path {repo_path!r} ist keine Datei")
            continue
        python_files = [p for p in directory.rglob("*.py") if ".git" not in p.parts][:2000]
        if not python_files:
            report.error(f"{name}: {path} enthält keine Python-Datei; der Import würde scheitern")


def check_schema(report: Report, doc: dict, schema_path: Path) -> None:
    try:
        import jsonschema
    except ImportError:
        report.warn("jsonschema ist nicht installiert; die Prüfung gegen schema/gallery.schema.json entfällt")
        return
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    try:
        validator.check_schema(schema)
    except jsonschema.exceptions.SchemaError as error:
        report.error(f"schema/gallery.schema.json ist selbst ungültig: {error.message}")
        return
    errors = sorted(validator.iter_errors(doc), key=lambda error: [str(part) for part in error.absolute_path])
    for error in errors[:20]:
        where = "/".join(str(part) for part in error.absolute_path) or "<root>"
        report.error(f"schema {where}: {error.message}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=ROOT, help="Gallery-Repository (Standard: dieses Repository)")
    parser.add_argument("--catalog", type=Path, default=None, help="Katalogdatei (Standard: <repo>/gallery.json)")
    parser.add_argument("--schema", action="store_true", help="zusätzlich gegen schema/gallery.schema.json prüfen")
    parser.add_argument("--no-fs", action="store_true", help="Dateisystemprüfung der Submodule überspringen")
    args = parser.parse_args()

    repo = args.repo.resolve()
    catalog_path = args.catalog or repo / "gallery.json"
    schema_path = repo / "schema" / "gallery.schema.json"
    report = Report()

    try:
        doc = json.loads(catalog_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"error: Katalog {catalog_path} nicht gefunden")
        return 1
    except json.JSONDecodeError as error:
        print(f"error: Katalog ist kein gültiges JSON: {error}")
        return 1
    if not isinstance(doc, dict):
        print("error: Katalog ist kein JSON-Objekt")
        return 1

    examples = check_structure(report, doc)
    check_budget(report, catalog_path, examples)
    entries = [check_entry(report, entry, index) for index, entry in enumerate(examples)]
    entries = [entry for entry in entries if entry]
    check_unique(report, entries)
    check_learning(report, entries)
    check_compare(report, doc, entries)
    if args.schema:
        check_schema(report, doc, schema_path)

    try:
        links = gitlinks(repo)
        modules = gitmodules(repo)
    except (RuntimeError, ValueError) as error:
        report.error(f"Gitlinks nicht lesbar: {error}")
        links, modules = {}, {}
    if links or modules:
        check_pins(report, entries, links, modules)
    if not args.no_fs:
        if links and not modules:
            report.warn("Keine .gitmodules gefunden; Dateisystemprüfung übersprungen")
        else:
            check_files(report, repo, entries)

    report.print()
    size_kib = catalog_path.stat().st_size / 1024
    summary = (
        f"{len(entries)} Einträge, {size_kib:.1f} KiB, {len(links)} Gitlinks, "
        f"{len(modules)} .gitmodules-Einträge: {len(report.errors)} Fehler, {len(report.warnings)} Warnungen"
    )
    print(("fehlgeschlagen: " if report.errors else "ok: ") + summary)
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
