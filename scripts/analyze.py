"""Summarize the combined 2020-2026 crime dataset.

Writes CSV tables to results/ and prints a short digest.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "crime_2020_2026.csv"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

df = pd.read_csv(DATA, parse_dates=["report_date"], dtype={"year": str})

# 1. Per-year totals, violent share, and night (MIDNIGHT shift) share
yearly = df.groupby("year").agg(
    total=("object_id", "size"),
    violent=("violent", "sum"),
    night=("night", "sum"),
    last_report=("report_date", "max"),
).reset_index()
yearly["violent_share_pct"] = (100 * yearly.violent / yearly.total).round(1)
yearly["night_share_pct"] = (100 * yearly.night / yearly.total).round(1)
yearly["last_report"] = yearly["last_report"].dt.date
yearly.to_csv(RES / "yearly_totals.csv", index=False)

# 2. Offense counts by year
offense = (df.pivot_table(index="offense", columns="year", values="object_id",
                          aggfunc="size", fill_value=0)
           .sort_values("2026", ascending=False))
offense.to_csv(RES / "offense_by_year.csv")

# 3. Violent crimes at night, by neighborhood cluster, per year
vn = df[df.violent & df.night]
cluster_year = (vn.pivot_table(index="cluster", columns="year", values="object_id",
                               aggfunc="size", fill_value=0))
cluster_year["total_2020_2026"] = cluster_year.sum(axis=1)
cluster_year.sort_values("total_2020_2026", ascending=False).to_csv(
    RES / "violent_night_by_cluster.csv")

# 4. Trend of the same cluster ranking: 2020-2023 vs 2024-2026
df["period"] = df.year.map(lambda y: "2020-2023" if y <= "2023" else "2024-2026")
period_totals = df.groupby(["period", "violent"]).size().unstack(fill_value=0)
period_totals.to_csv(RES / "period_violent_split.csv")

# Digest
print("== Yearly totals ==")
print(yearly.to_string(index=False))
print("\n== Top 10 offenses, 2026 vs 2020 ==")
print(offense[["2020", "2026"]].head(10).to_string())
print("\n== Top 10 clusters for violent night incidents (all years) ==")
print(cluster_year.sort_values("total_2020_2026", ascending=False)
      .head(10)[["total_2020_2026"]].to_string())
print("\n== Violent incidents by period ==")
print(period_totals.to_string())
