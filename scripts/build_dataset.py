"""Build one normalized crime dataset for 2020-2026.

Sources:
- 2020-2023: the multi-year history export (one copy is enough; it holds
  every year 2008-2026, so we keep only REPORT_DAT years 2020-2023).
- 2024, 2025, 2026: the per-year exports in data/raw/.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "crime_2020_2026.csv"
HISTORY = Path("/mnt/user-data/uploads/Crime_Incidents_-_2020.csv")  # not committed (too large for GitHub)

KEEP = ["REPORT_DAT", "OFFENSE", "SHIFT", "METHOD", "WARD", "DISTRICT",
        "NEIGHBORHOOD_CLUSTER", "BLOCK", "LATITUDE", "LONGITUDE", "OBJECTID"]
VIOLENT = {"HOMICIDE", "SEX ABUSE", "ASSAULT W/DANGEROUS WEAPON", "ROBBERY"}


def load(path, years):
    df = pd.read_csv(path, usecols=lambda c: c in KEEP, dtype=str)
    df["year"] = df["REPORT_DAT"].str[:4]
    df = df[df["year"].isin(years)]
    return df


history = load(HISTORY, ["2020", "2021", "2022", "2023"])
recent = pd.concat(
    [load(RAW / "Crime_Incidents_2024.csv", ["2024"]),
     load(RAW / "Crime_Incidents_2025.csv", ["2025"]),
     load(RAW / "Crime_Incidents_2026.csv", ["2026"])]
)
df = pd.concat([history, recent], ignore_index=True)
df = df.drop_duplicates(subset=["OBJECTID"])
df["report_date"] = pd.to_datetime(df["REPORT_DAT"].str[:10], errors="coerce")
df["violent"] = df["OFFENSE"].isin(VIOLENT)
df["night"] = df["SHIFT"].eq("MIDNIGHT")
df["ward"] = df["WARD"]
df["cluster"] = df["NEIGHBORHOOD_CLUSTER"]
out = df[["OBJECTID", "report_date", "year", "OFFENSE", "SHIFT", "METHOD", "ward",
          "DISTRICT", "cluster", "BLOCK", "LATITUDE", "LONGITUDE", "violent", "night"]]
out.columns = ["object_id", "report_date", "year", "offense", "shift", "method", "ward",
               "district", "cluster", "block", "lat", "lon", "violent", "night"]
OUT.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT, index=False)
print("rows:", len(out))
print(out.groupby("year").size().to_string())
