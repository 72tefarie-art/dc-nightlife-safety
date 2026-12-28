"""Per-area data for the place lookup. Shared by the public map and private lookup.

Contains only area-level numbers and cluster centroids (mean position of
night-time violent reports in each cluster). No individual incident points.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
YEARS = 7


def clusters_data():
    df = pd.read_csv(ROOT / "data" / "processed" / "crime_2020_2026.csv", dtype={"year": str})
    df = df.dropna(subset=["cluster", "lat", "lon"])
    vn = df[df.violent & df.night]
    pop = pd.read_csv(ROOT / "results" / "cluster_population.csv").set_index("NEIGHBORHOOD_CLUSTER").population
    scores = pd.read_csv(ROOT / "results" / "area_scores.csv").set_index("cluster")
    rows = []
    for name, g in vn.groupby("cluster"):
        p = pop.get(name)
        if p is None or pd.isna(p) or p < 5000:
            continue
        s = scores.loc[name] if name in scores.index else None
        rows.append({
            "cluster": name,
            "area": str(s.area) if s is not None and isinstance(s.area, str) else "",
            "night_violent_per_100k_per_year": round(float(len(g) / YEARS / p * 100000), 1),
            "grade": str(s.grade) if s is not None else "",
            "lat": round(float(g.lat.mean()), 5),
            "lon": round(float(g.lon.mean()), 5),
        })
    rows.sort(key=lambda r: -r["night_violent_per_100k_per_year"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return {"clusters": rows, "total_ranked": len(rows)}
