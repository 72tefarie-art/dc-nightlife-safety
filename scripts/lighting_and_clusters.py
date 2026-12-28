"""Name the neighborhood clusters and measure lighting near violent night-time incidents.

Outputs (results/):
- violent_night_by_cluster_named.csv : counts per cluster with neighborhood names
- violent_night_lighting_by_cluster.csv : per cluster, how far incidents are from the
  nearest active street light (median metres, and share more than 46 m / 150 ft away)

Specialty_Lighting.csv lists guide signs, arches and building lights, not street
lights, so it is not used here.
"""
from pathlib import Path
import math
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, RES = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "results"
DARK_M = 46  # about 150 feet

names = pd.read_csv(RAW / "Neighborhood_Clusters.csv", encoding="utf-8-sig",
                    usecols=["NAME", "NBH_NAMES", "TYPE"])
names = names.rename(columns={"NAME": "cluster", "NBH_NAMES": "neighborhoods"})

df = pd.read_csv(PROC / "crime_2020_2026.csv", dtype={"year": str})
vn = df[df.violent & df.night].dropna(subset=["lat", "lon", "cluster"])
by_cluster = vn.groupby("cluster").size().rename("violent_night_2020_2026").reset_index()
named = by_cluster.merge(names[["cluster", "neighborhoods"]], on="cluster", how="left")
named.sort_values("violent_night_2020_2026", ascending=False).to_csv(
    RES / "violent_night_by_cluster_named.csv", index=False)

# Active street lights, in local metres (equirectangular is accurate enough at DC scale)
lights = pd.read_csv(RAW / "Street_Lights.csv", dtype=str, low_memory=False,
                     usecols=["LAT", "LON", "ASSETSTATUS"])
lights = lights[lights.ASSETSTATUS.eq("Active")].dropna(subset=["LAT", "LON"])
lat0 = 38.9
def to_xy(lat, lon):
    x = np.radians(lon) * 6371000 * math.cos(math.radians(lat0))
    y = np.radians(lat) * 6371000
    return np.column_stack([x, y])
tree = cKDTree(to_xy(lights.LAT.astype(float).values, lon=lights.LON.astype(float).values))

xy = to_xy(vn.lat.values, vn.lon.values)
dist, _ = tree.query(xy, k=1)
vn = vn.assign(light_dist_m=dist)
lighting = vn.groupby("cluster").agg(
    incidents=("light_dist_m", "size"),
    median_light_dist_m=("light_dist_m", "median"),
    dark_share_pct=("light_dist_m", lambda s: round(100 * (s > DARK_M).mean(), 1)),
).reset_index()
lighting = lighting.merge(names[["cluster", "neighborhoods"]], on="cluster", how="left")
lighting.sort_values("dark_share_pct", ascending=False).round(1).to_csv(
    RES / "violent_night_lighting_by_cluster.csv", index=False)

print("active lights:", len(lights))
print("incidents with location:", len(vn))
print("overall dark share (>46 m from light): %.1f%%" % (100 * (dist > DARK_M).mean()))
print(lighting.sort_values("dark_share_pct", ascending=False).head(8)
      [["cluster", "incidents", "median_light_dist_m", "dark_share_pct"]].round(1).to_string(index=False))
