"""Build the route simulator on a real street map.

Writes docs/simulator.html (public) and private/simulator.html (same file).
The browser asks OSRM for real walking routes between two DC Metro stations,
then scores each route by the aggregated violent night-time grid. Only grid
counts and station names are embedded. Nothing personal is sent.

Station coordinates are approximate and should be checked before relying on them.
"""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "results" / "violent_night_2025_2026.geojson"
PUB = ROOT / "docs" / "simulator.html"
PRIV = ROOT / "private" / "simulator.html"
N = 40

geo = json.loads(GEO.read_text())
pts = np.array([[f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]]
                for f in geo["features"]])
lat0, lat1 = float(pts[:, 0].min()), float(pts[:, 0].max())
lon0, lon1 = float(pts[:, 1].min()), float(pts[:, 1].max())
grid = np.zeros((N, N), dtype=int)
for la, lo in pts:
    i = min(N - 1, int((la - lat0) / (lat1 - lat0) * N))
    j = min(N - 1, int((lo - lon0) / (lon1 - lon0) * N))
    grid[j, i] += 1  # grid[row=lon index][col=lat index]
nz = grid[grid > 0]
scale = float(np.percentile(nz, 95)) if nz.size else 1.0

STATIONS = [  # approximate Metro station coordinates; verify before use
    ["Dupont Circle", 38.9096, -77.0434],
    ["U Street", 38.9168, -77.0289],
    ["Columbia Heights", 38.9286, -77.0328],
    ["Gallery Place", 38.8983, -77.0221],
    ["Foggy Bottom", 38.9002, -77.0498],
    ["Eastern Market", 38.8843, -76.9963],
    ["Navy Yard", 38.8763, -77.0029],
    ["Woodley Park", 38.9250, -77.0524],
    ["Shaw-Howard", 38.9126, -77.0222],
]
data = {"grid": grid.tolist(), "scale": scale, "n": N,
        "bounds": [lat0, lat1, lon0, lon1], "stations": STATIONS}

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: walking simulator</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
html,body{margin:0;height:100%;font:15px/1.45 system-ui,sans-serif;color:#1d1d1f}
#wrap{display:flex;height:100%}
#map{flex:1;min-width:0}
#panel{width:300px;overflow-y:auto;background:#f5f6f8;border-left:1px solid #ddd;padding:14px;box-sizing:border-box}
#panel h1{font-size:19px;margin:0 0 6px}
.note{background:#fff8e1;border:1px solid #f5e08a;border-radius:8px;padding:8px 10px;font-size:12px;margin-bottom:10px}
.routes{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:10px 0}
button{padding:9px 4px;border:1px solid #c7ccd6;border-radius:8px;background:#fff;font:inherit;cursor:pointer}
button:disabled{opacity:.5;cursor:default}
.card{background:#fff;border:1px solid #e1e4ea;border-radius:10px;padding:10px 12px;margin-top:10px;font-size:14px}
.guard{font-style:italic;color:#2f3e7a;margin-top:8px}
.muted{color:#6b6b70;font-size:12px}
#scene{width:100%;height:auto;display:block;border-radius:10px;border:1px solid #cfe3f5}
@media (max-width:700px){#wrap{flex-direction:column}#panel{width:auto;border-left:0;border-top:1px solid #ddd;max-height:45%}}
</style></head>
<body><div id="wrap">
<div id="map"></div>
<aside id="panel">
<h1>Walking simulator</h1>
<div class="note"><strong>Practice only.</strong> Routes are scored by reported violent night-time incidents (2025 to 2026) in each area they cross. It is a teaching tool, not a live safety signal.</div>
<div class="card" id="trip">Round <strong id="round">1</strong> of 6. Score: <strong id="score">0</strong></div>
<div class="routes">
<button data-r="0" id="b0">Route 1</button><button data-r="1" id="b1">Route 2</button><button data-r="2" id="b2">Route 3</button>
</div>
<canvas id="scene" width="540" height="300"></canvas>
<div class="card" id="walkline" style="min-height:2.5em"></div>
<div class="card" id="result">Pick the route you would walk. The guardian will show what it crossed.</div>
<button id="next" style="margin-top:8px;width:100%" disabled>Next round</button>
<p class="muted">Routes from OpenStreetMap's routing service. Station locations are approximate.</p>
</aside></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script>
const DATA = __DATA__;
const N = DATA.n, G = DATA.grid, SCALE = DATA.scale, B = DATA.bounds, ST = DATA.stations;
const map = L.map("map").setView([38.9, -77.02], 13);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18, attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);
map.createPane("heat"); map.getPane("heat").style.zIndex = 400; map.getPane("heat").style.pointerEvents = "none";
map.createPane("routes"); map.getPane("routes").style.zIndex = 650;
const layers = L.layerGroup().addTo(map);
const RISK_COLORS = ["#2f9e44", "#f59f00", "#e03131"];
function colorByRisk(list) {
  const order = list.map((o, idx) => ({ idx, score: o.score })).sort((a, b) => a.score - b.score);
  order.forEach((o, rank) => { list[o.idx].color = RISK_COLORS[rank]; });
}
let round = 1, score = 0, options = [], picked = -1, walker = null;

// Shade the grid cells with reports so the risk is visible under the streets
(function shadeGrid(){
  const dlat = (B[1] - B[0]) / N, dlon = (B[3] - B[2]) / N;
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const v = Math.min(1, G[j][i] / SCALE);
    if (v <= 0) continue;
    const s = B[0] + i * dlat, w = B[2] + j * dlon;
    L.rectangle([[s, w], [s + dlat, w + dlon]], {stroke: false, fillColor: "#e03131",
      fillOpacity: 0.06 + 0.35 * v, interactive: false, pane: "heat"}).addTo(layers);
  }
})();

function cellOf(lat, lon) {
  const dlat = (B[1] - B[0]) / N, dlon = (B[3] - B[2]) / N;
  const i = Math.min(N - 1, Math.max(0, Math.floor((lat - B[0]) / dlat)));
  const j = Math.min(N - 1, Math.max(0, Math.floor((lon - B[2]) / dlon)));
  return [i, j];
}
// Score: share of sampled points on the route that fall in a high-report cell
function scoreRoute(coords) {
  let hot = 0, total = 0, cells = new Set();
  for (let k = 0; k < coords.length; k++) {
    const [lon, lat] = coords[k];
    const [i, j] = cellOf(lat, lon);
    const key = i * N + j;
    if (cells.has(key)) continue;
    cells.add(key); total++;
    if (G[j][i] / SCALE >= 0.5) hot++;
  }
  return { hot, total, score: Math.round(100 * hot / Math.max(1, total)) };
}
// Decode Valhalla's encoded polyline (precision 6) into [lon, lat] pairs
function decodePoly6(str) {
  let i = 0, lat = 0, lng = 0; const out = [];
  while (i < str.length) {
    let b, sh = 0, res = 0;
    do { b = str.charCodeAt(i++) - 63; res |= (b & 0x1f) << sh; sh += 5; } while (b >= 0x20);
    lat += (res & 1) ? ~(res >> 1) : (res >> 1);
    sh = 0; res = 0;
    do { b = str.charCodeAt(i++) - 63; res |= (b & 0x1f) << sh; sh += 5; } while (b >= 0x20);
    lng += (res & 1) ? ~(res >> 1) : (res >> 1);
    out.push([lng / 1e6, lat / 1e6]);
  }
  return out;
}
async function fetchRoutes(a, b) {
  const body = {
    locations: [{ lat: a[1], lon: a[2] }, { lat: b[1], lon: b[2] }],
    costing: "pedestrian", alternates: 2, units: "kilometers"
  };
  const r = await fetch("https://valhalla1.openstreetmap.de/route", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  });
  if (!r.ok) throw new Error("routing failed");
  const j = await r.json();
  const trips = [j.trip, ...(j.alternates || []).map(x => x.trip)].filter(Boolean).slice(0, 3);
  if (!trips.length) throw new Error("no routes");
  return trips.map(t => {
    const coords = decodePoly6(t.legs[0].shape);
    return { coords, meters: Math.round(t.summary.length * 1000), ...scoreRoute(coords) };
  });
}
function pickPair() {
  let a, b;
  do { a = ST[Math.floor(Math.random() * ST.length)]; b = ST[Math.floor(Math.random() * ST.length)]; }
  while (a === b);
  return [a, b];
}
function drawOptions() {
  layers.eachLayer(l => { if (l.options && l.options.isRoute) layers.removeLayer(l); });
  options.forEach((o, idx) => {
    const latlngs = o.coords.map(([x, y]) => [y, x]);
    const hit = L.polyline(latlngs, {color: "#000", weight: 26, opacity: 0.01, isRoute: true, pane: "routes"}).addTo(layers);
    hit.on("click", () => choose(idx));
    hit.bindTooltip(`Route ${idx + 1}`);
    L.polyline(latlngs, {
      color: o.color, weight: picked === idx ? 8 : 5,
      opacity: picked === -1 || picked === idx ? 0.95 : 0.4, isRoute: true, interactive: false, pane: "routes"
    }).addTo(layers);
  });
}
function sectionNote(coords, k) {
  const [lon, lat] = coords[k];
  const [i, j] = cellOf(lat, lon);
  const v = G[j][i] / SCALE;
  if (v >= 0.5) return "You are passing a section with several reports in 2025 and 2026. Keep to busy, lit streets and keep moving.";
  if (v > 0) return "A section with a few reports in 2025 and 2026. Stay alert.";
  return "A quieter section, with few or no reports in 2025 and 2026.";
}
function riskAt(coords, k) {
  const [lon, lat] = coords[k];
  const [i, j] = cellOf(lat, lon);
  return Math.min(1, G[j][i] / SCALE);
}
const SC = document.getElementById("scene"), sx = SC.getContext("2d");
let sceneRisk = 0, sceneOff = 0, sceneRun = false;
function drawScene() {
  const W = SC.width, H = SC.height, horizon = 110;
  sx.clearRect(0, 0, W, H);
  // sky
  const sky = sx.createLinearGradient(0, 0, 0, horizon);
  sky.addColorStop(0, "#8fd3ff"); sky.addColorStop(1, "#e6f6ff");
  sx.fillStyle = sky; sx.fillRect(0, 0, W, horizon);
  // clouds drifting
  sx.fillStyle = "rgba(255,255,255,0.9)";
  for (let c = 0; c < 4; c++) {
    const cx = ((c * 170 - sceneOff * 0.15) % (W + 120) + W + 120) % (W + 120) - 60, cy = 30 + (c % 2) * 22;
    sx.beginPath(); sx.arc(cx, cy, 16, 0, 7); sx.arc(cx + 18, cy - 6, 20, 0, 7); sx.arc(cx + 40, cy, 16, 0, 7); sx.fill();
  }
  // ground
  sx.fillStyle = "#7fcf5a"; sx.fillRect(0, horizon, W, H - horizon);
  // flower rows: pink on the left, yellow on the right; orange tint where risk is higher
  const tint = sceneRisk;
  const pink = `rgb(${Math.round(244 - 20 * tint)},${Math.round(166 - 60 * tint)},${Math.round(200 - 120 * tint)})`;
  const yellow = `rgb(${Math.round(247)},${Math.round(209 - 70 * tint)},${Math.round(84 - 50 * tint)})`;
  for (let row = 0; row < 6; row++) {
    const y = horizon + 10 + row * row * 4 + row * 6;
    const size = 3 + row * 1.6;
    const shift = (sceneOff * (0.4 + row * 0.25)) % 22;
    for (let x = -shift; x < W; x += 22) {
      sx.fillStyle = pink; sx.beginPath(); sx.arc(x, y + (row % 2) * 4, size, 0, 7); sx.fill();
      sx.fillStyle = yellow; sx.beginPath(); sx.arc(W - x, y + (row % 2) * 4, size, 0, 7); sx.fill();
    }
  }
  // path in perspective
  sx.fillStyle = "#f2d9a6";
  sx.beginPath(); sx.moveTo(W * 0.42, horizon); sx.lineTo(W * 0.58, horizon);
  sx.lineTo(W * 0.92, H); sx.lineTo(W * 0.08, H); sx.closePath(); sx.fill();
  sx.fillStyle = "rgba(0,0,0,0.06)";
  for (let t = 0; t < 8; t++) {
    const yy = horizon + ((sceneOff * 2 + t * 28) % (H - horizon));
    const half = 4 + (yy - horizon) * 0.12;
    sx.fillRect(W / 2 - half, yy, half * 2, 3);
  }
  // avatar, bobbing while walking
  const bob = sceneRun ? Math.sin(sceneOff * 0.4) * 3 : 0;
  const ax = W / 2, ay = H - 40 + bob;
  sx.fillStyle = "#2f3e7a"; sx.fillRect(ax - 12, ay - 6, 9, 22); sx.fillRect(ax + 3, ay - 6, 9, 22);
  sx.fillStyle = "#ffd166"; sx.beginPath(); sx.roundRect(ax - 16, ay - 40, 32, 36, 8); sx.fill();
  sx.fillStyle = "#f4a261"; sx.beginPath(); sx.arc(ax, ay - 48, 13, 0, 7); sx.fill();
  // safety gauge (top-left)
  sx.fillStyle = "rgba(255,255,255,0.85)"; sx.fillRect(8, 8, 150, 26);
  sx.fillStyle = "#e9ecef"; sx.fillRect(14, 16, 138, 10);
  sx.fillStyle = tint > 0.5 ? "#e8590c" : "#2f9e44";
  sx.fillRect(14, 16, 138 * (1 - tint), 10);
  sx.fillStyle = "#1d1d1f"; sx.font = "bold 11px sans-serif";
  sx.fillText("Safety", 14, 30);
}
function sceneLoop() {
  sceneOff += sceneRun ? 3 : 0.4;
  drawScene();
  requestAnimationFrame(sceneLoop);
}
sceneLoop();
function animateWalk(coords) {
  if (walker) cancelAnimationFrame(walker);
  const panel = document.getElementById("walkline");
  sceneRun = true;
  const marker = L.circleMarker([coords[0][1], coords[0][0]], {radius: 8, color: "#1d1d1f", fillColor: "#fff", fillOpacity: 1, weight: 3, isRoute: true}).addTo(layers);
  let k = 0;
  const step = () => {
    k = Math.min(coords.length - 1, k + 1);
    marker.setLatLng([coords[k][1], coords[k][0]]);
    sceneRisk = riskAt(coords, k);
    sceneRun = k < coords.length - 1;
    if (k % 20 === 0 || k === coords.length - 1) {
      panel.textContent = k === coords.length - 1 ? "You have arrived." : sectionNote(coords, k);
    }
    if (k < coords.length - 1) walker = requestAnimationFrame(step);
    else walker = null;
  };
  walker = requestAnimationFrame(step);
}
function choose(idx) {
  if (picked !== -1) return;
  picked = idx;
  const mine = options[idx];
  const best = Math.min(...options.map(o => o.score));
  score += 100 - mine.score;
  document.getElementById("score").textContent = score;
  const verdict = mine.score === best ? "Lowest-risk of the three. Good read."
    : "Another route crossed fewer high-report areas. Compare before you commit next time.";
  document.getElementById("result").innerHTML =
    `<div>Route ${idx + 1}: ${(mine.meters / 1000).toFixed(1)} km, crossed ${mine.hot} high-report sections of ${mine.total} (risk ${mine.score}/100). ${verdict}</div>` +
    `<div class="guard">Guardian: prefer the route with fewer high-report sections, and stick to lit, busy streets. Call 911 in an emergency.</div>`;
  document.querySelectorAll("button[data-r]").forEach(b => b.disabled = true);
  document.getElementById("next").disabled = round >= 6;
  drawOptions();
  animateWalk(mine.coords);
  if (round >= 6) {
    document.getElementById("next").textContent = "Finish";
    document.getElementById("next").disabled = false;
  }
}
async function newRound() {
  picked = -1;
  document.getElementById("round").textContent = round;
  document.getElementById("result").textContent = "Loading real walking routes...";
  document.querySelectorAll("button[data-r]").forEach(b => b.disabled = true);
  document.getElementById("next").disabled = true;
  try {
    const [a, b] = pickPair();
    options = await fetchRoutes(a, b);
    colorByRisk(options);
    document.getElementById("trip").innerHTML = `Round <strong>${round}</strong> of 6, from ${a[0]} to ${b[0]}. Score: <strong>${score}</strong>`;
    document.getElementById("result").innerHTML =
      `<div>You are leaving <strong>${a[0]}</strong> station, heading to <strong>${b[0]}</strong>. There are three ways to walk there.</div>` +
      `<div class="muted" style="margin-top:6px">Choose Route 1, 2, or 3. Then you will walk it, and the guardian will narrate what you pass.</div>`;
    [0, 1, 2].forEach(i => { const bt = document.getElementById("b" + i); if (bt) bt.disabled = !options[i]; });
    [0, 1, 2].forEach(i => { const b = document.getElementById("b" + i); if (b && options[i]) b.style.borderColor = options[i].color; });
    drawOptions();
    const all = options.flatMap(o => o.coords);
    map.fitBounds(L.latLngBounds(all.map(([x, y]) => [y, x])), {padding: [30, 30]});
  } catch (e) {
    document.getElementById("result").textContent = "Could not load routes. Check your connection and try again.";
  }
}
document.querySelectorAll("button[data-r]").forEach(b => b.addEventListener("click", () => choose(Number(b.dataset.r))));
document.getElementById("next").addEventListener("click", () => {
  if (round >= 6) {
    document.getElementById("result").innerHTML = `<strong>Finished.</strong> Your total is ${score} points across 6 rounds. Higher means lower-risk routes. Refresh to play again.`;
    document.getElementById("next").disabled = true; return;
  }
  round += 1; newRound();
});
newRound();
</script></body></html>
"""

html = HTML.replace("__DATA__", json.dumps(data))
PUB.parent.mkdir(exist_ok=True)
PRIV.parent.mkdir(exist_ok=True)
PUB.write_text(html)
PRIV.write_text(html)
print("wrote", PUB, "and", PRIV, "stations:", len(STATIONS))
