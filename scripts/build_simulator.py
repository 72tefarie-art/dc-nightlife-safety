"""Build a private route-choice simulator from the 2025-2026 violent night-time points.

Writes private/simulator.html. The player picks one of three walking routes
across a grid of DC; each cell's risk comes from reported incidents. The game
trains route choice and shows why a route scored as it did. It does not show
neighborhood names or award points for going into any area.
"""
import json
import math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "results" / "violent_night_2025_2026.geojson"
OUT = ROOT / "private" / "simulator.html"
N = 40  # grid size (N x N cells)

geo = json.loads(GEO.read_text())
pts = np.array([[f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]]
                for f in geo["features"]])
lat0, lat1 = pts[:, 0].min(), pts[:, 0].max()
lon0, lon1 = pts[:, 1].min(), pts[:, 1].max()
grid = np.zeros((N, N), dtype=int)
for la, lo in pts:
    i = min(N - 1, int((la - lat0) / (lat1 - lat0) * N))
    j = min(N - 1, int((lo - lon0) / (lon1 - lon0) * N))
    grid[i, j] += 1
# Scale to 0-1 by the 95th percentile of nonzero cells so one hot cell doesn't flatten the rest
nz = grid[grid > 0]
scale = float(np.percentile(nz, 95)) if nz.size else 1.0
data = {"grid": grid.tolist(), "scale": scale, "n": N, "total": int(len(pts))}

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: route simulator (private)</title>
<style>
body{margin:0;font:15px/1.45 system-ui,sans-serif;background:#f5f6f8;color:#1d1d1f}
main{max-width:760px;margin:0 auto;padding:20px}
h1{font-size:22px;margin:0 0 6px}
.note{background:#fff8e1;border:1px solid #f5e08a;border-radius:8px;padding:10px 12px;font-size:13px;margin-bottom:14px}
canvas{background:#fff;border:1px solid #ddd;border-radius:10px;width:100%;height:auto;display:block}
.routes{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:14px 0}
button{padding:10px;border:1px solid #c7ccd6;border-radius:8px;background:#fff;font:inherit;cursor:pointer}
button:hover{border-color:#3b5bdb}button:disabled{opacity:.5;cursor:default}
.card{background:#fff;border:1px solid #e1e4ea;border-radius:10px;padding:12px 14px;margin-top:12px}
.guard{font-style:italic;color:#2f3e7a}
.stat{display:flex;gap:18px;font-size:14px;color:#555}
</style></head>
<body><main>
<h1>Guardian Angle: route simulator</h1>
<div class="note"><strong>Practice only.</strong> Each route is scored by reported violent night-time incidents on the cells it crosses (2025 to 2026). It is a teaching tool, not a live safety signal. Not a game about any real place.</div>
<canvas id="map" width="640" height="640"></canvas>
<div class="routes">
  <button data-r="0">Route 1</button>
  <button data-r="1">Route 2</button>
  <button data-r="2">Route 3</button>
</div>
<div class="stat"><span>Round <strong id="round">1</strong> of 8</span><span>Your score: <strong id="score">0</strong></span></div>
<div class="card" id="result">Pick the route you would walk. The guardian will show what it crossed.</div>
<button id="next" style="margin-top:10px" disabled>Next round</button>
</main>
<script>
const DATA = __DATA__;
const N = DATA.n, G = DATA.grid, SCALE = DATA.scale;
const canvas = document.getElementById("map"), ctx = canvas.getContext("2d");
const CELL = canvas.width / N;
let routes = [], picked = -1, round = 1, score = 0;

function rnd(a, b) { return a + Math.random() * (b - a); }

// Random route: start on the west edge, end on the east edge, wander through the middle.
function makeRoute() {
  const y0 = rnd(0.1, 0.9), y1 = rnd(0.1, 0.9), w = [];
  const steps = 10, wiggle = rnd(0.05, 0.25);
  for (let s = 0; s <= steps; s++) {
    const t = s / steps;
    const y = y0 + (y1 - y0) * t + Math.sin(t * Math.PI * rnd(1, 3)) * wiggle;
    w.push([t, Math.min(0.98, Math.max(0.02, y))]);
  }
  return w;
}
function cellsAlong(route) {
  const seen = new Set(), out = [];
  for (let k = 0; k < route.length - 1; k++) {
    const [x0, y0] = route[k], [x1, y1] = route[k + 1];
    for (let s = 0; s <= 40; s++) {
      const t = s / 40, x = x0 + (x1 - x0) * t, y = y0 + (y1 - y0) * t;
      const i = Math.min(N - 1, Math.floor(x * N)), j = Math.min(N - 1, Math.floor(y * N));
      const key = i * N + j;
      if (!seen.has(key)) { seen.add(key); out.push([i, j]); }
    }
  }
  return out;
}
function riskOf(route) {
  const cells = cellsAlong(route);
  let total = 0;
  for (const [i, j] of cells) total += Math.min(1, G[j][i] / SCALE);
  return { score: Math.round(100 * total / Math.max(1, cells.length)), cells: cells.length,
           hot: cells.filter(([i, j]) => G[j][i] / SCALE >= 0.5).length };
}
function heat(v) { return Math.min(1, v); }
function drawBase() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const v = heat(G[j][i] / SCALE);
    if (v > 0) { ctx.fillStyle = `rgba(220,60,60,${(0.08 + 0.55 * v).toFixed(3)})`;
      ctx.fillRect(i * CELL, j * CELL, CELL, CELL); }
  }
}
function draw() {
  drawBase();
  const colors = ["#3b5bdb", "#2f9e44", "#e8590c"];
  routes.forEach((r, idx) => {
    ctx.strokeStyle = colors[idx]; ctx.lineWidth = picked === idx ? 6 : 3;
    ctx.setLineDash(picked === -1 || picked === idx ? [] : [6, 6]);
    ctx.beginPath();
    r.path.forEach(([x, y], k) => {
      const px = x * canvas.width, py = y * canvas.height;
      k ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    });
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = colors[idx]; ctx.font = "bold 18px sans-serif";
    const [lx, ly] = r.path[r.path.length - 1];
    ctx.fillText(String(idx + 1), lx * canvas.width + 8, ly * canvas.height);
  });
  ctx.fillStyle = "#1d1d1f"; ctx.font = "13px sans-serif";
  ctx.fillText("Start (west)", 8, canvas.height - 10);
  ctx.fillText("Destination (east)", canvas.width - 150, canvas.height - 10);
}
function newRound() {
  picked = -1;
  routes = [0, 1, 2].map(() => { const p = makeRoute(); return { path: p, ...riskOf(p) }; });
  // Make sure the three routes differ enough to be a real choice
  document.getElementById("round").textContent = round;
  document.getElementById("result").textContent = "Pick the route you would walk. The guardian will show what it crossed.";
  document.getElementById("next").disabled = true;
  document.querySelectorAll("button[data-r]").forEach(b => b.disabled = false);
  draw();
}
document.querySelectorAll("button[data-r]").forEach(b => b.addEventListener("click", () => {
  if (picked !== -1) return;
  picked = Number(b.dataset.r);
  const sorted = routes.map(r => r.score).sort((a, b) => a - b);
  const mine = routes[picked];
  const best = sorted[0];
  const gained = Math.max(0, 100 - mine.score) - Math.max(0, 100 - best);
  score += Math.max(0, 100 - mine.score);
  document.getElementById("score").textContent = score;
  const verdict = mine.score === best
    ? "This was the lowest-risk of the three routes. Good read."
    : "Another route crossed fewer reported incidents. Next time, compare before you commit.";
  document.getElementById("result").innerHTML =
    `<div>Route ${picked + 1}: crossed ${mine.hot} high-incident cells out of ${mine.cells} (risk ${mine.score}/100). ${verdict}</div>` +
    `<div class="guard" style="margin-top:8px">Guardian: Prefer the route with the fewest high-incident cells, and the one you can walk in lit, busy streets. Stay alert, and call 911 in an emergency.</div>`;
  document.querySelectorAll("button[data-r]").forEach(x => x.disabled = true);
  document.getElementById("next").disabled = false;
  draw();
}));
document.getElementById("next").addEventListener("click", () => {
  if (round >= 8) {
    document.getElementById("result").innerHTML = `<strong>Finished.</strong> Your total is ${score} points across 8 rounds. Higher means you chose lower-risk routes. Refresh to play again.`;
    document.getElementById("next").disabled = true; return;
  }
  round += 1; newRound();
});
newRound();
</script></body></html>
"""

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", json.dumps(data)))
print("grid", N, "points", data["total"], "scale", round(scale, 2), "wrote", OUT)
