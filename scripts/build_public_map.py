"""Build a public, aggregated crime map for GitHub Pages: docs/map.html.

Privacy choices:
- Counts only, in grid cells of about 550 m. No individual points.
- Cells with fewer than MIN_COUNT incidents are dropped.
- Sex abuse is excluded entirely.
- Covers 2025 and 2026 violent incidents (homicide, assault with a dangerous
  weapon, robbery).
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "crime_2020_2026.csv"
OUT = ROOT / "docs" / "map.html"
CELL = 0.005       # degrees, about 550 m north-south
MIN_COUNT = 10
INCLUDE = {"HOMICIDE", "ASSAULT W/DANGEROUS WEAPON", "ROBBERY"}

df = pd.read_csv(DATA, dtype={"year": str}).dropna(subset=["lat", "lon"])
df = df[df.year.isin(["2025", "2026"]) & df.offense.isin(INCLUDE)]
df["ci"] = (df.lat // CELL).astype(int)
df["cj"] = (df.lon // CELL).astype(int)
cells = df.groupby(["ci", "cj"]).size().reset_index(name="count")
cells = cells[cells["count"] >= MIN_COUNT]
features = []
for r in cells.itertuples():
    lat0, lon0 = r.ci * CELL, r.cj * CELL
    ring = [[lon0, lat0], [lon0 + CELL, lat0], [lon0 + CELL, lat0 + CELL],
            [lon0, lat0 + CELL], [lon0, lat0]]
    features.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
                     "properties": {"count": int(r.count)}})
geo = {"type": "FeatureCollection", "features": features}
max_count = int(cells["count"].max()) if len(cells) else 1

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: reported violent crime map, 2025-2026</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
html,body{margin:0;height:100%;font:14px/1.4 system-ui,sans-serif}
#map{position:absolute;inset:0}
#note{position:absolute;z-index:999;top:10px;left:50px;max-width:360px;background:#fff;padding:10px 12px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
#legend{position:absolute;z-index:999;bottom:24px;right:10px;background:#fff;padding:8px 10px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
</style></head>
<body>
<div id="note"><strong>Reported violent crime, 2025 to 2026</strong><br>
Homicide, assault with a dangerous weapon, and robbery, in areas of about 550 m. Areas with fewer than 10 reports are hidden. Darker areas have more reports, and busy areas show more because more people pass through them. Source: DC Metropolitan Police Department, via Open Data DC.</div>
<div id="legend"><strong>Reports per area</strong><br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.25)"></span> 10 to __LOW__<br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.6)"></span> __LOW__ to __HIGH__<br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.9)"></span> __HIGH__ and up</div>
<div id="map"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
const GEO = __GEO__;
const MAX = __MAX__;
const map = L.map("map").setView([38.9, -77.02], 12);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18, attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);
function fill(c) {
  const t = Math.min(1, c / MAX);
  return `rgba(220,60,60,${(0.25 + 0.65 * t).toFixed(2)})`;
}
L.geoJSON(GEO, {
  style: f => ({ color: "transparent", weight: 0, fillColor: fill(f.properties.count), fillOpacity: 1 }),
  onEachFeature: (f, layer) => layer.bindTooltip(`${f.properties.count} reports (2025-2026)`)
}).addTo(map);
</script></body></html>
"""
low, high = max(10, round(max_count / 3)), round(2 * max_count / 3)
html = (HTML.replace("__GEO__", json.dumps(geo)).replace("__MAX__", str(max_count))
            .replace("__LOW__", str(low)).replace("__HIGH__", str(high)))
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(html)
print("cells shown:", len(features), "max count:", max_count, "wrote", OUT)
