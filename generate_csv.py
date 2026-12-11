from pathlib import Path
from datetime import datetime
import pandas as pd
import os
import unicodedata

from csv_utils import read_semicolon_csv
from team_config import get_csv_files
from usc_team_names import get_usc_team, replace_usc_names


def load_csv_robust(file_path):
    return read_semicolon_csv(file_path)


def normalize_search_text(value):
    text = str(value or "").lower().replace("�", "u")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


csv_dir = Path("csvdata")

csv_files = get_csv_files()

rename_map = {
    "Datum": "Datum",
    "Uhrzeit": "Uhrzeit",
    "Mannschaft 1": "Heim",
    "Mannschaft 2": "Gast",
    "Schiedsgericht": "SR",
    "Gastgeber": "Gastgeber",
    "Austragungsort": "Ort",
    "Spielrunde": "Spielrunde"
}

dfs = []

for file, team_code in csv_files:

    file_path = csv_dir / file
    if not file_path.exists():
        print(f"⚠️ CSV nicht gefunden, wird übersprungen: {file_path}")
        continue

    df = load_csv_robust(file_path)

    df.columns = df.columns.str.strip()
    df = df.rename(columns=rename_map)

    if "Datum und Uhrzeit" in df.columns:

        dt = pd.to_datetime(
            df["Datum und Uhrzeit"]
            .astype(str)
            .str.replace(",", "", regex=False)
            .str.strip(),
            format="%d.%m.%Y %H:%M:%S",
            errors="coerce",
        )

        df["Datum"] = dt.dt.strftime("%d.%m.%Y")
        df["Uhrzeit"] = dt.dt.strftime("%H:%M")

    def contains_usc(row):

        fields = [
            "Heim",
            "Gast",
            "SR",
            "Gastgeber",
            "Mannschaft 1: Verein",
            "Mannschaft 2: Verein",
            "Schiedsgericht: Verein",
            "Gastgeber: Verein",
        ]

        text = " ".join(normalize_search_text(row.get(f, "")) for f in fields)
        return "usc munster" in text or "usc muenster" in text

    if df.empty:
        continue
    df = df.loc[df.apply(contains_usc, axis=1)].copy()
    if df.empty:
        continue

    df["USC_Team"] = df.apply(lambda row: get_usc_team(row, team_code), axis=1)

    for col in ["Heim", "Gast", "SR", "Gastgeber", "Ort", "Spielrunde"]:
        df[col] = df.apply(lambda row: replace_usc_names(row.get(col, ""), team_code), axis=1)

    dfs.append(df)


if not dfs:
    raise RuntimeError("Keine USC-Spiele zur CSV-Erstellung gefunden")

df_all = pd.concat(dfs, ignore_index=True)

print("📊 Anzahl Spiele im df_all:", len(df_all))
print("🔍 Spalten:", df_all.columns.tolist())

df_all["Datum_DT"] = pd.to_datetime(
    df_all["Datum"],
    format="%d.%m.%Y",
    errors="coerce"
)

tage_map = {
    "Monday": "Mo",
    "Tuesday": "Di",
    "Wednesday": "Mi",
    "Thursday": "Do",
    "Friday": "Fr",
    "Saturday": "Sa",
    "Sunday": "So"
}

df_all["Tag"] = df_all["Datum_DT"].dt.day_name().map(tage_map)


def format_uhrzeit(uhr):

    if uhr in ("00:00:00", "00:00"):
        return "???"

    try:
        return datetime.strptime(uhr, "%H:%M:%S").strftime("%H:%M")
    except:
        return uhr


df_all["Uhrzeit"] = df_all["Uhrzeit"].apply(format_uhrzeit)

for col in ["Heim", "Gast", "SR", "Gastgeber"]:

    df_all[col] = (
        df_all[col]
        .astype(str)
        .str.replace(r'\b(USC-[U\d]+-\d) II\b', r'\1', regex=True)
    )

df_all = df_all.sort_values(by=["Datum_DT", "Uhrzeit"])

print(f"🔍 Anzahl Zeilen: {len(df_all)}")
print(f"📄 Spalten: {df_all.columns.tolist()}")

print("📁 Aktuelles Arbeitsverzeichnis:", os.getcwd())
print("📂 Ordnerinhalt:", os.listdir())

csv_path = Path("docs/spielplan.csv")

try:
    df_all.to_csv(csv_path, index=False, sep=";", encoding="utf-8-sig")
    print(f"✅ CSV-Datei erfolgreich gespeichert unter: {csv_path.resolve()}")
except Exception as e:
    print("❌ Fehler beim Schreiben der CSV-Datei:", e)
    raise
