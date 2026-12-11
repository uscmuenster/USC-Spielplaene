from __future__ import annotations

import csv
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from team_config import get_download_sources

CSV_DIR = Path("csvdata")
STATUS_PATH = Path("docs/data_status.json")
REQUIRED_COLUMNS = {
    "Datum und Uhrzeit", "Mannschaft 1", "Mannschaft 2",
    "Schiedsgericht", "Gastgeber", "Austragungsort", "Spielrunde",
}


def validate_csv(payload: bytes) -> None:
    for encoding in ("utf-8-sig", "cp1252", "latin1"):
        try:
            content = payload.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("CSV-Kodierung nicht lesbar")
    reader = csv.reader(io.StringIO(content), delimiter=";", strict=True)
    header = next(reader, [])
    columns = {name.strip() for name in header}
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise ValueError("Ungültiges CSV-Format; fehlende Spalten: " + ", ".join(sorted(missing)))
    home_idx = header.index("Mannschaft 1")
    away_idx = header.index("Mannschaft 2")
    if not any(len(row) > max(home_idx, away_idx) and row[home_idx].strip()
               and row[away_idx].strip() for row in reader):
        raise ValueError("CSV enthält keine Begegnungen")


def download_file(url: str, target_path: Path) -> None:
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=60) as response:
        payload = response.read()
    validate_csv(payload)
    if target_path.exists() and target_path.read_bytes() == payload:
        return
    temp_path = target_path.with_name(target_path.name + ".tmp")
    try:
        temp_path.write_bytes(payload)
        os.replace(temp_path, target_path)
    finally:
        temp_path.unlink(missing_ok=True)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main() -> None:
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        previous = json.loads(STATUS_PATH.read_text(encoding="utf-8")).get("sources", {})
    except (OSError, ValueError, AttributeError):
        previous = {}

    report = {"last_attempt": utc_now(), "sources": {}}
    missing_sources = []
    cached_sources = []
    for source in get_download_sources():
        target = CSV_DIR / source["datei"]
        label = f"{source['team']} {source['wettbewerb']}"
        print(f"Download: {label} -> {target.name}", flush=True)
        status = {
            "team": source["team"],
            "competition": source["wettbewerb"],
            "last_success": previous.get(target.name, {}).get("last_success"),
        }
        try:
            download_file(source["link"], target)
            status.update(status="current", last_success=utc_now())
        except (HTTPError, URLError, OSError, ValueError, csv.Error) as exc:
            status["error"] = str(exc)
            if isinstance(exc, HTTPError):
                status["http_status"] = exc.code
                # Nur ausgewählte Diagnose-Header, keine Cookies oder Tokens.
                headers = {
                    name: exc.headers.get(name)
                    for name in ("Server", "Content-Type", "Retry-After",
                                 "Via", "CF-Mitigated", "CF-Ray", "X-Cache",
                                 "X-Sucuri-Block")
                    if exc.headers and exc.headers.get(name)
                }
                status["response_headers"] = headers
                print(f"HTTP-Diagnose {label}: {exc.code}; "
                      f"Header: {json.dumps(headers, ensure_ascii=False)}", flush=True)
                if exc.fp is not None:
                    exc.close()
            try:
                validate_csv(target.read_bytes())
            except (OSError, ValueError, csv.Error):
                status["status"] = "missing"
                missing_sources.append(label)
                print(f"::error::{label}: {exc}; keine gültige lokale CSV vorhanden", flush=True)
            else:
                status["status"] = "cached"
                cached_sources.append(label)
                print(f"::warning::{label}: {exc}; bisherige CSV bleibt erhalten", flush=True)
        report["sources"][target.name] = status

    report["complete"] = not (cached_sources or missing_sources)
    STATUS_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("## Aktualisierung der Volleyball-Spielpläne\n\n")
            for filename, status in report["sources"].items():
                error = status.get("error", "").replace("\n", " ")
                summary.write(f"- {status['team']} ({filename}): {status['status']} {error}\n")
    if missing_sources:
        raise SystemExit("Keine gültige CSV vorhanden: " + ", ".join(missing_sources))
    if cached_sources:
        print("Teilaktualisierung; alte Daten für: " + ", ".join(cached_sources), flush=True)
    else:
        print("Alle konfigurierten Volleyball-Quellen erfolgreich geprüft.", flush=True)


if __name__ == "__main__":
    main()
