# USC-Spielpläne

Dieses Repository veröffentlicht die Volleyball-Spielpläne des USC Münster als Webseite, kombinierte CSV und ICS-Kalender.

## Struktur

- `config/team_sources.csv`: Mannschaften, Wettbewerbe, Download-URLs und Dateinamen.
- `csvdata/`: zuletzt gültige SAMS-CSV-Dateien; manuell gepflegte Dateien ohne Download-URL bleiben erhalten.
- `download_volleyball_csv.py`: prüft jede konfigurierte Download-Quelle einzeln, validiert die CSV und ersetzt vorhandene Daten erst bei Erfolg.
- `usc_spielplan.py`: erzeugt `docs/index.html` und `docs/indexapp.html`.
- `generate_csv.py`: erzeugt `docs/spielplan.csv`.
- `usc_spielplan_ics.py`: erzeugt `docs/usc_spielplan.ics`.
- `docs/data_status.json`: Status des letzten Abrufs pro Download-Quelle und Zeitpunkt des letzten erfolgreichen Abrufs (sofern bekannt).
- `docs/index_trainer.html`: Weiterleitung zur regulären Spielplanansicht, damit bestehende Links gültig bleiben.

## Automatisierung

Der Gesamtworkflow in `.github/workflows/gesamtworkflow.yml` läuft werktags um 06:17 UTC, am Wochenende um 06:17 und 18:17 UTC (insgesamt neun geplante Läufe pro Woche). Ein manueller Start bleibt möglich. GitHub kann geplante Läufe verzögert ausführen.

Der Workflow führt die Unit-Tests aus, lädt die CSVs, erstellt alle Ausgabedateien und committet Änderungen gemeinsam. Für die Veröffentlichung über GitHub Pages bleibt das bestehende Secret `GH_PAT` erforderlich. Bei einem manuellen Start wird ausschließlich in den ausgewählten Branch gepusht.

Bei einem HTTP- oder Formatfehler wird eine vorhandene gültige CSV behalten und eine Warnung in den Logs und der Job-Zusammenfassung ausgegeben. Der Status `cached` bedeutet, dass die Quelle nicht aktuell abgerufen werden konnte. Fehlt auch eine gültige lokale Datei, bricht der Workflow vor der Veröffentlichung ab. `last_success: null` bedeutet, dass noch kein erfolgreicher Abruf mit der neuen Statusprotokollierung dokumentiert wurde.

### WVV-Quellen

HTTP 403 bedeutet, dass der Server den Zugriff verweigert; die Ursache ist damit noch nicht eindeutig geklärt. Die konfigurierten URLs werden nicht automatisch durch alternative, unbestätigte Endpunkte ersetzt. Die offizielle XML-Schnittstelle für Vereinshomepages ist unter https://www.volleyball.nrw/ergebnisse/ beschrieben. API-Schlüssel können beim WVV angefragt werden.

## Lokal ausführen

Python 3.10 oder neuer, aus dem Repository-Wurzelverzeichnis:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -p 'test_*.py'
python download_volleyball_csv.py
python usc_spielplan.py
python generate_csv.py
python usc_spielplan_ics.py
```

Änderungen an den generierten HTML-/CSV-/ICS-Dateien werden über die Python-Skripte vorgenommen. GitHub Pages veröffentlicht das Verzeichnis `docs/` des dafür konfigurierten Branches.
