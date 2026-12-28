"""Summaries for the bias-crime and juvenile-arrest files, plus a GeoJSON
export of recent violent night-time incidents for the map app."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"

bias = pd.read_csv(RAW / "Bias_Crime.csv", dtype=str)
bias["year"] = bias["REPORT_YEAR"]
by_year_bias = bias.pivot_table(index="TYPE_OF_HATE_BIAS", columns="year",
                                values="OBJECTID", aggfunc="size", fill_value=0)
by_year_bias.to_csv(RES / "bias_by_type_year.csv")

juv = pd.read_csv(RAW / "Juvenile_Arrests.csv", dtype=str)
juv["year"] = juv["ARREST_DATE"].str[:4]
juv_year = juv.groupby("year").size().rename("arrests").reset_index()
juv_year.to_csv(RES / "juvenile_arrests_by_year.csv", index=False)
juv_charge = juv.groupby("TOP_CHARGE_DESC").size().sort_values(ascending=False).head(15)
juv_charge.to_csv(RES / "juvenile_top_charges.csv", header=["arrests"])

print("Bias crimes by year:", bias.year.value_counts().sort_index().to_dict())
print("Bias top types:", bias.TYPE_OF_HATE_BIAS.value_counts().head(5).to_dict())
print("Juvenile arrests by year:", juv_year.set_index("year").arrests.to_dict())
print("Juvenile top charges:", juv_charge.head(5).to_dict())

# GeoJSON: violent night-time incidents, 2025-2026, for the map app
df = pd.read_csv(PROC / "crime_2020_2026.csv", dtype={"year": str})
recent = df[df.violent & df.night & df.year.isin(["2025", "2026"])].dropna(subset=["lat", "lon"])
features = [
    {"type": "Feature",
     "geometry": {"type": "Point", "coordinates": [round(r.lon, 6), round(r.lat, 6)]},
     "properties": {"offense": r.offense, "year": r.year, "cluster": r.cluster,
                    "block": r.block}}
    for r in recent.itertuples()
]
geo = {"type": "FeatureCollection", "features": features}
(RES / "violent_night_2025_2026.geojson").write_text(json.dumps(geo))
print("GeoJSON points:", len(features))
