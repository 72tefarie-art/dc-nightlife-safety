"""Score and grade DC neighborhood clusters by the kind of crime they have.

Method (all weights are assumptions you can change in WEIGHTS below):
1. Each incident gets a severity weight by offense type.
2. Night-time (MIDNIGHT shift) incidents get an extra multiplier.
3. Each cluster's weighted score is the average per year over 2020-2026.
4. Clusters are graded A to F by percentile across all clusters, so a grade
   means "relative to other DC clusters", not an absolute safety rating.
5. Each cluster gets a crime profile: share violent, share property, share at night.

Raw counts favor busy areas. No population data is used here, so this is not a
per-resident rate. Outputs: results/area_scores.csv and private/area_scores.md.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "crime_2020_2026.csv"
NAMES = ROOT / "results" / "violent_night_by_cluster_named.csv"
OUT_CSV = ROOT / "results" / "area_scores.csv"
OUT_MD = ROOT / "private" / "area_scores.md"

WEIGHTS = {  # severity by offense (assumption, tune as needed)
    "HOMICIDE": 10, "SEX ABUSE": 8, "ASSAULT W/DANGEROUS WEAPON": 6,
    "ROBBERY": 5, "BURGLARY": 3, "ARSON": 3,
    "MOTOR VEHICLE THEFT": 2, "THEFT F/AUTO": 2, "THEFT/OTHER": 1,
}
NIGHT_MULTIPLIER = 1.5
PROPERTY = {"BURGLARY", "MOTOR VEHICLE THEFT", "THEFT F/AUTO", "THEFT/OTHER", "ARSON"}
MULTI_EVENT_MULTIPLIER = 1.25  # block-day-shift proxy: several offenses at one block in one shift
MIN_INCIDENTS = 100  # below this, flag the cluster as low volume
MIN_RESIDENTS = 5000  # below this, a per-resident rate is unreliable, so no grade
YEARS = 7            # 2020 to 2026

df = pd.read_csv(DATA, dtype={"year": str})
df = df.dropna(subset=["cluster"])
df["weight"] = df.offense.map(WEIGHTS).fillna(1) * df.night.map({True: NIGHT_MULTIPLIER, False: 1.0})
df["is_property"] = df.offense.isin(PROPERTY)
# Proxy for one event with several offenses: 2+ incidents on the same block, date and shift.
# Victims are not in the data, so this is a rough signal, not a per-person count.
event_key = df.block.fillna("") + "|" + pd.to_datetime(df.report_date).dt.strftime("%Y-%m-%d") + "|" + df["shift"].fillna("")
df["multi_event"] = event_key.map(event_key.value_counts()).gt(1)
df["weight"] = df.weight * df.multi_event.map({True: MULTI_EVENT_MULTIPLIER, False: 1.0})

g = df.groupby("cluster")
scores = pd.DataFrame({
    "incidents": g.size(),
    "weighted_total": g.weight.sum(),
    "violent_share_pct": g.violent.mean() * 100,
    "property_share_pct": g.is_property.mean() * 100,
    "night_share_pct": g.night.mean() * 100,
})
scores["weighted_per_year"] = scores.weighted_total / YEARS
# Per-resident rates: population from ACS tracts mapped to clusters (see results/cluster_population.csv)
pop = pd.read_csv(ROOT / "results" / "cluster_population.csv").set_index("NEIGHBORHOOD_CLUSTER").population
scores["population"] = scores.index.map(pop)
scores["violent_per_100k_per_year"] = g.violent.sum() / YEARS / scores.population * 100000
scores["total_per_100k_per_year"] = scores.incidents / YEARS / scores.population * 100000
scores["weighted_per_100k_per_year"] = scores.weighted_per_year / scores.population * 100000
# Grade on the per-resident score. Clusters with no residents (parks, base) get no grade.
eligible = scores.population.ge(MIN_RESIDENTS)
scores["percentile"] = scores.weighted_per_100k_per_year.where(eligible).rank(pct=True)
scores["grade"] = pd.cut(scores.percentile, [0, 0.2, 0.4, 0.6, 0.8, 1.0],
                         labels=["A", "B", "C", "D", "F"], include_lowest=True).astype(str)
scores.loc[scores.population.isna(), "grade"] = "n/a (no residents)"
scores.loc[scores.population.lt(MIN_RESIDENTS), "grade"] = "n/a (too few residents)"
scores["low_volume"] = scores.incidents < MIN_INCIDENTS
top = (df.groupby(["cluster", "offense"]).size().reset_index(name="n")
         .sort_values("n", ascending=False).drop_duplicates("cluster"))
scores["top_offense"] = scores.index.map(top.set_index("cluster").offense)

names = pd.read_csv(ROOT / "data" / "raw" / "Neighborhood_Clusters.csv", encoding="utf-8-sig") \
    .rename(columns={"NAME": "cluster", "NBH_NAMES": "neighborhoods"}).set_index("cluster").neighborhoods
scores["area"] = scores.index.map(names)
scores = scores.reset_index().sort_values("weighted_per_100k_per_year", ascending=False, na_position="last")
scores.round(1).to_csv(OUT_CSV, index=False)

OUT_MD.parent.mkdir(exist_ok=True)
lines = ["# Area scores (private)", "",
         "Grades use weighted incidents per 100k residents, relative to other DC clusters. Population is from ACS tracts. See `scripts/score_areas.py` for the method and weights.", "",
         "| Grade | Cluster | Area | Population | Violent /100k/yr | Weighted /100k/yr | Violent % | Property % | Night % | Top offense | Low volume |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
for r in scores.itertuples():
    lines.append(f"| {r.grade} | {r.cluster} | {r.area} | {r.population:,.0f} | {r.violent_per_100k_per_year:.0f} | "
                 f"{r.weighted_per_100k_per_year:.0f} | {r.violent_share_pct:.1f} | {r.property_share_pct:.1f} | "
                 f"{r.night_share_pct:.1f} | {r.top_offense} | {'yes' if r.low_volume else ''} |")
OUT_MD.write_text("\n".join(lines) + "\n")
print(scores[["grade", "cluster", "area", "weighted_per_100k_per_year", "violent_per_100k_per_year"]]
      .head(8).round(1).to_string(index=False))
print("...")
print(scores[["grade", "cluster", "area", "violent_per_100k_per_year"]].tail(4).round(1).to_string(index=False))
