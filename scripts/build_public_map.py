"""Build a public, aggregated crime map for GitHub Pages: docs/map.html.

Privacy choices:
- Counts only, in grid cells of about 550 m. No individual points.
- Cells with fewer than MIN_COUNT incidents are dropped.
- Sex abuse is excluded entirely.
- Covers 2025 and 2026 violent incidents (homicide, assault with a dangerous
  weapon, robbery).
"""
import json
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lookup_data import clusters_data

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
#wrap{display:flex;height:100%}
#mapbox{position:relative;flex:1;min-width:0}
#map{position:absolute;inset:0}
#note{position:absolute;z-index:999;top:10px;left:50px;max-width:340px;background:#fff;padding:10px 12px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
#legend{position:absolute;z-index:999;bottom:24px;right:10px;background:#fff;padding:8px 10px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
#panel{width:300px;overflow-y:auto;background:#f5f6f8;border-left:1px solid #ddd;padding:14px;box-sizing:border-box}
#panel h2{font-size:17px;margin:0 0 6px}
#panel input{width:100%;padding:9px 10px;border:1px solid #c7ccd6;border-radius:8px;font:inherit;box-sizing:border-box}
#panel button{margin-top:8px;width:100%;padding:9px;border:0;border-radius:8px;background:#3b5bdb;color:#fff;font:inherit;cursor:pointer}
#panel .card{background:#fff;border:1px solid #e1e4ea;border-radius:10px;padding:10px 12px;margin-top:12px;font-size:14px}
#panel .big{font-size:24px;font-weight:600}
#panel .muted{color:#6b6b70;font-size:12px}
#panel .guard{font-style:italic;color:#2f3e7a;margin-top:8px}
@media (max-width:700px){#wrap{flex-direction:column}#panel{width:auto;border-left:0;border-top:1px solid #ddd;max-height:45%}}
</style></head>
<body>
<div id="wrap"><div id="mapbox"><div id="note"><strong>Reported violent crime, 2025 to 2026</strong><br>
Homicide, assault with a dangerous weapon, and robbery, in areas of about 550 m. Areas with fewer than 10 reports are hidden. Darker areas have more reports, and busy areas show more because more people pass through them. Source: DC Metropolitan Police Department, via Open Data DC.</div>
<div id="legend"><strong>Reports per area</strong><br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.25)"></span> 10 to __LOW__<br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.6)"></span> __LOW__ to __HIGH__<br>
<span style="display:inline-block;width:14px;height:14px;background:rgba(220,60,60,.9)"></span> __HIGH__ and up</div>
<div id="map"></div></div>
<aside id="panel"><h2>Check a place</h2>
<form id="f"><input id="q" placeholder="Bar, restaurant, or address in DC" required><button>Check</button></form>
<div id="out"></div>
<p class="muted">Area-level only. Your search is not stored. Cluster boundaries are approximate, and this is not a guarantee of safety. The search goes to OpenStreetMap.</p></aside></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
const GEO = __GEO__;
const MAX = __MAX__;
const LOOKUP = __LOOKUP__;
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

const out = document.getElementById("out");
function esc(t){return String(t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function nearest(lat,lon){let best=null,bd=Infinity;for(const c of LOOKUP.clusters){const d=(c.lat-lat)**2+((c.lon-lon)*Math.cos(lat*Math.PI/180))**2;if(d<bd){bd=d;best=c;}}return best;}
document.getElementById("f").addEventListener("submit", async e=>{
  e.preventDefault();
  const q=document.getElementById("q").value.trim();
  out.innerHTML='<div class="card muted">Looking up the area...</div>';
  try{
    const url="https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=us&viewbox=-77.13,38.99,-76.90,38.79&bounded=1&q="+encodeURIComponent(q+", Washington, DC");
    const hits=await (await fetch(url,{headers:{"Accept-Language":"en"}})).json();
    if(!hits.length){out.innerHTML='<div class="card">Could not find that place in DC. Try a street address.</div>';return;}
    const c=nearest(parseFloat(hits[0].lat),parseFloat(hits[0].lon));
    out.innerHTML=`<div class="card">
      <div class="muted">${esc(hits[0].display_name.split(",").slice(0,3).join(","))}</div>
      <div style="margin-top:6px"><strong>Neighborhood:</strong> ${esc(c.area||c.cluster)}</div>
      <div class="big" style="margin-top:6px">${c.night_violent_per_100k_per_year}</div>
      <div class="muted">violent night-time reports per 100,000 residents per year, 2020 to 2026</div>
      <div style="margin-top:8px"><strong>Rank:</strong> ${c.rank} of ${LOOKUP.total_ranked} (1 = highest)</div>
      <div style="margin-top:4px"><strong>Overall grade:</strong> ${esc(c.grade)} (all hours)</div>
      <div class="muted" style="margin-top:8px">Check the walk from the station on Street View before you go.</div>
      <div class="guard">Pick the lit, busy route. Call 911 in an emergency.</div></div>`;
  }catch(err){out.innerHTML='<div class="card">Lookup failed. Check your connection and try again.</div>';}
});
</script></body></html>
"""
low, high = max(10, round(max_count / 3)), round(2 * max_count / 3)
html = (HTML.replace("__LOOKUP__", json.dumps(clusters_data()))
            .replace("__GEO__", json.dumps(geo)).replace("__MAX__", str(max_count))
            .replace("__LOW__", str(low)).replace("__HIGH__", str(high)))
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(html)
print("cells shown:", len(features), "max count:", max_count, "wrote", OUT)
