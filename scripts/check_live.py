#!/usr/bin/env python3
"""Read-only comparison of the public gallery with the release catalog."""
import argparse
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from validate_catalog import ROOT, slugify


def published(base: str) -> dict:
    entries = {}
    while True:
        url = f"{base}/api/gallery?limit=100&offset={len(entries)}&sort=title"
        with urllib.request.urlopen(url, timeout=30) as response:
            data = json.load(response)
        before = len(entries)
        entries.update((entry["slug"], entry) for entry in data["entries"])
        if len(entries) >= data["total"]:
            return entries
        if len(entries) == before:
            raise RuntimeError("Galerie liefert keine weiteren Einträge")


def differences(item: dict, entry: dict) -> list[str]:
    errors = []
    for key in ("category", "tags", "title", "license", "repo_url", "repo_path", "learning"):
        if item.get(key) != entry.get(key) and (key != "learning" or key in item):
            errors.append(key)
    if item["description"][:300] != entry["description"]:
        errors.append("description")
    if item["commit"] != entry["commit_sha"]:
        errors.append("commit")
    for key in ("player_url", "edit_url", "preview_url", "zip_url"):
        if not entry.get(key):
            errors.append(key)
    return errors


def exercise(browser, entry: dict, base: str) -> None:
    context = browser.new_context(locale="de-DE")
    try:
        page = context.new_page()
        page.set_default_timeout(30000)
        page.goto(entry["player_url"], wait_until="domcontentloaded")
        frame = page.frame_locator("#editor-preview")
        player = frame.locator(".gallery-play")
        frame.locator('.gallery-play[data-presented="true"], .gallery-play[data-phase="ready"] .line.stdout, '
                      '.gallery-play[data-failed="true"]').first.wait_for(state="attached", timeout=150000)
        page.wait_for_timeout(1500)
        if player.get_attribute("data-failed") == "true":
            raise RuntimeError(player.locator(".line.stderr").last.inner_text())
        if player.get_attribute("data-presented") == "true":
            player.locator(".world-canvas").wait_for(state="visible")
        if entry.get("preview_url"):
            preview = context.request.get(base + entry["preview_url"])
            if not preview.ok or not preview.headers.get("content-type", "").startswith("image/"):
                raise RuntimeError(f"Vorschaubild: HTTP {preview.status}")
        if parse_qs(urlsplit(entry["edit_url"]).query).get("zip") != [entry["zip_url"]]:
            raise RuntimeError("Editor verweist auf ein anderes ZIP")
        page.goto(entry["edit_url"], wait_until="domcontentloaded")
        dialog = page.locator("dialog[open]")
        with page.expect_response(lambda response: response.url == entry["zip_url"]) as download:
            dialog.get_by_role("button", name="OK", exact=True).click()
        if not download.value.ok:
            raise RuntimeError(f"ZIP: HTTP {download.value.status}")
        with zipfile.ZipFile(io.BytesIO(download.value.body())) as archive:
            if not archive.read("main.py").strip() or archive.testzip():
                raise RuntimeError("Leere Startdatei oder defektes ZIP")
            for asset in json.loads(archive.read("licenses.json")):
                if not archive.getinfo(asset["filename"]).file_size:
                    raise RuntimeError(f"Leeres Medium: {asset['filename']}")
            if entry.get("learning") and not {"miniworlds.json", "greenfoot.json"}.intersection(archive.namelist()):
                raise RuntimeError("Aufgaben im ZIP fehlen")
        dialog.get_by_role("button", name="OK", exact=True).click()
        page.locator(".topbar").filter(has_text=entry["title"]).first.wait_for()
    finally:
        context.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "gallery.json")
    parser.add_argument("--base", default="https://gallery.miniworlds.opencoding.de")
    parser.add_argument("--browser", action="store_true", help="Player und Editor in Chromium testen")
    parser.add_argument("--slug", help="Nur ein Katalogbeispiel prüfen")
    args = parser.parse_args()
    entries = published(args.base.rstrip("/"))
    expected = {slugify(item["name"]): item for item in json.loads(args.catalog.read_text())["examples"]}
    if args.slug:
        if args.slug not in expected:
            parser.error("Unbekannter Slug")
        expected = {args.slug: expected[args.slug]}
    failed = set()
    runnable = []
    for slug, item in expected.items():
        entry = entries.get(slug)
        errors = differences(item, entry) if entry else ["nicht veröffentlicht"]
        if errors:
            failed.add(slug)
            print(f"{slug}: {', '.join(errors)}")
        if entry and entry.get("player_url") and entry.get("edit_url"):
            runnable.append(entry)
    if args.browser:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for entry in runnable:
                start = time.monotonic()
                try:
                    exercise(browser, entry, args.base.rstrip("/"))
                    print(f"{entry['slug']}: Player und Editor OK", flush=True)
                except Exception as error:
                    failed.add(entry["slug"])
                    print(f"{entry['slug']}: {str(error)[:350]}", flush=True)
                time.sleep(max(0, 5.2 - (time.monotonic() - start)))
            browser.close()
    print(f"{len(expected)} erwartet, {len(expected.keys() & entries.keys())} gefunden, {len(failed)} mit Abweichungen")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
