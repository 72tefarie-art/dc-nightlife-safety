"""Build a private place lookup: private/lookup.html.

Type a bar or restaurant, get its neighborhood cluster, its rank, and its
violent night-time rate per resident. Runs in the browser; nothing is stored.

Approximations (say so on the card):
- A place is assigned to the cluster whose night-time incidents have the
  nearest centroid. Cluster boundaries are not in the repo, so this is rough.
- Geocoding uses OpenStreetMap Nominatim, bounded to DC.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "crime_2020_2026.csv"
SCORES = ROOT / "results" / "area_scores.csv"
POP = ROOT / "results" / "cluster_population.csv"
OUT = ROOT / "private" / "lookup.html"
YEARS = 7

df = pd.read_csv(DATA, dtype={"year": str}).dropna(subset=["cluster", "lat", "lon"])
vn = df[df.violent & df.night]
pop = pd.read_csv(POP).set_index("NEIGHBORHOOD_CLUSTER").population
scores = pd.read_csv(SCORES).set_index("cluster")
rows = []
for name, g in vn.groupby("cluster"):
    p = pop.get(name)
    if p is None or pd.isna(p) or p < 5000:
        continue  # too few residents for a per-resident rate
    rows.append({
        "cluster": name,
        "area": scores.area.get(name, "") if name in scores.index else "",
        "night_violent_per_100k_per_year": round(len(g) / YEARS / p * 100000, 1),
        "grade": str(scores.grade.get(name, "")) if name in scores.index else "",
        "lat": round(float(g.lat.mean()), 5),
        "lon": round(float(g.lon.mean()), 5),
    })
clusters = sorted(rows, key=lambda r: -r["night_violent_per_100k_per_year"])
for i, r in enumerate(clusters, 1):
    r["rank"] = i
data = {"clusters": clusters, "total_ranked": len(clusters)}

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: check a place (private)</title>
<style>
body{margin:0;font:15px/1.45 system-ui,sans-serif;background:#f5f6f8;color:#1d1d1f}
main{max-width:620px;margin:0 auto;padding:20px}
h1{font-size:22px;margin:0 0 8px}
.note{background:#fff8e1;border:1px solid #f5e08a;border-radius:8px;padding:10px 12px;font-size:13px;margin-bottom:14px}
form{display:flex;gap:8px}
input{flex:1;padding:10px 12px;border:1px solid #c7ccd6;border-radius:8px;font:inherit}
button{padding:10px 14px;border:0;border-radius:8px;background:#3b5bdb;color:#fff;font:inherit;cursor:pointer}
.card{background:#fff;border:1px solid #e1e4ea;border-radius:10px;padding:14px;margin-top:14px}
.big{font-size:28px;font-weight:600}
.muted{color:#6b6b70;font-size:13px}
.guard{font-style:italic;color:#2f3e7a;margin-top:10px}
</style></head>
<body><main>
<h1>Check a place</h1>
<div class="note"><strong>Area-level only.</strong> Your search is not stored. The result describes the neighborhood, not the exact spot. A rough assignment by nearest incident centroid, since cluster boundaries are not included. Not a guarantee of safety.</div>
<form id="f"><input id="q" placeholder="Bar, restaurant, or address in DC" required><button>Check</button></form>
<div id="out"></div>
</main>
<script>
const DATA = __DATA__;
const out = document.getElementById("out");
function esc(s){return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));}
function nearest(lat, lon){
  let best=null, bd=Infinity;
  for (const c of DATA.clusters){
    const d=(c.lat-lat)**2+((c.lon-lon)*Math.cos(lat*Math.PI/180))**2;
    if(d<bd){bd=d;best=c;}
  }
  return best;
}
document.getElementById("f").addEventListener("submit", async e=>{
  e.preventDefault();
  const q=document.getElementById("q").value.trim();
  out.innerHTML='<div class="card muted">Looking up the area...</div>';
  try{
    const url="https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=us&viewbox=-77.13,38.99,-76.90,38.79&bounded=1&q="+encodeURIComponent(q+", Washington, DC");
    const r=await fetch(url,{headers:{"Accept-Language":"en"}});
    const hits=await r.json();
    if(!hits.length){out.innerHTML='<div class="card">Could not find that place in DC. Try a street address.</div>';return;}
    const lat=parseFloat(hits[0].lat), lon=parseFloat(hits[0].lon);
    const c=nearest(lat,lon);
    out.innerHTML=`<div class="card">
      <div class="muted">${esc(hits[0].display_name.split(",").slice(0,3).join(","))}</div>
      <div style="margin-top:8px"><strong>Neighborhood:</strong> ${esc(c.area||c.cluster)} (${esc(c.cluster)})</div>
      <div class="big" style="margin-top:8px">${c.night_violent_per_100k_per_year}</div>
      <div class="muted">violent night-time reports per 100,000 residents per year, 2020 to 2026</div>
      <div style="margin-top:10px"><strong>Rank:</strong> ${c.rank} of ${DATA.total_ranked} areas (1 = highest)</div>
      <div style="margin-top:4px"><strong>Overall grade:</strong> ${esc(c.grade)} (all hours)</div>
      <div class="muted" style="margin-top:10px">Check the walk from the station on Street View before you go. Busy areas show more reports because more people pass through them.</div>
      <div class="guard">Guardian: pick the lit, busy route, and call 911 in an emergency.</div></div>`;
  }catch(err){out.innerHTML='<div class="card">Lookup failed. Check your connection and try again.</div>';}
});
</script></body></html>
"""
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", json.dumps(data)))
print("ranked clusters:", len(clusters), "wrote", OUT)
print("top 3:", [(c["cluster"], c["night_violent_per_100k_per_year"]) for c in clusters[:3]])
