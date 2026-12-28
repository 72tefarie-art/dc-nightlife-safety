"""Build the static GitHub Pages site in docs/ from the results tables.

Writes docs/index.html with the data embedded, so it needs no server or extra files.
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "index.html"

yearly = pd.read_csv(RES / "yearly_totals.csv", dtype={"year": str})
clusters = pd.read_csv(RES / "violent_night_by_cluster_named.csv")
data = {
    "yearly": yearly[["year", "total", "violent", "violent_share_pct"]].to_dict("records"),
    "clusters": [
        {"name": r.cluster, "area": r.neighborhoods if isinstance(r.neighborhoods, str) else "",
         "count": int(r.violent_night_2020_2026)}
        for r in clusters.itertuples()
    ],
}

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: DC crime by area</title>
<style>
:root{--ink:#1d1d1f;--muted:#6b6b70;--line:#e5e5ea;--bar:#3b5bdb;--bar2:#a5b4fc;--bg:#fafafa}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:960px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:20px;margin:36px 0 8px}
.sub{color:var(--muted);margin:0 0 20px}
.note{background:#fff8e1;border:1px solid #f5e08a;border-radius:8px;padding:12px 14px;font-size:14px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px}
.row{display:grid;grid-template-columns:120px 1fr 90px;gap:10px;align-items:center;padding:6px 0;font-size:14px}
.row .label{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar{height:14px;border-radius:4px;background:var(--bar)}
.bar.alt{background:var(--bar2)}
.num{text-align:right;font-variant-numeric:tabular-nums}
.years{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;align-items:end;height:200px}
.col{display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;font-size:12px}
.col .stack{width:100%;display:flex;flex-direction:column;justify-content:flex-end;height:100%}
.col .v{background:var(--bar)}.col .t{background:var(--bar2)}
.legend{font-size:13px;color:var(--muted);margin:8px 0}
input{width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:8px;font:inherit;margin:8px 0 12px}
footer{color:var(--muted);font-size:13px;margin-top:40px}
</style></head>
<body><main>
<h1>Guardian Angle: DC crime by area</h1>
<p class="sub">Reported incidents from MPD data, 2020 to 2026. Counts only, not per-person risk.</p>
<div class="note"><strong>Read this first.</strong> These are reported incidents, not your chance of being a victim. Busy areas have more incidents because more people pass through them. 2026 is a partial year. Crime reports arrive late, so recent counts may rise.</div>

<h2>Incidents by year</h2>
<div class="card">
  <div class="legend">Dark bar: all incidents. Light bar: violent incidents (homicide, sex abuse, assault with a dangerous weapon, robbery).</div>
  <div class="years" id="years"></div>
</div>

<h2>Violent night-time incidents by neighborhood</h2>
<p class="sub">Night means the MIDNIGHT shift, about 11 PM to 7 AM. Totals cover 2020 to 2026.</p>
<div class="card">
  <input id="filter" placeholder="Filter by neighborhood name">
  <div id="clusters"></div>
</div>

<footer>Source: DC Metropolitan Police Department incident data via Open Data DC; neighborhood clusters from DC Office of Planning. Built from the Guardian Angle repo.</footer>
</main>
<script>
const DATA = __DATA__;

const years = document.getElementById("years");
const maxTotal = Math.max(...DATA.yearly.map(d => d.total));
for (const y of DATA.yearly) {
  const col = document.createElement("div"); col.className = "col";
  const stack = document.createElement("div"); stack.className = "stack";
  const total = document.createElement("div"); total.className = "v";
  total.style.height = (100 * y.total / maxTotal) + "%";
  total.title = y.total.toLocaleString() + " total";
  const viol = document.createElement("div"); viol.className = "t";
  viol.style.height = (100 * y.violent / maxTotal) + "%";
  viol.title = y.violent.toLocaleString() + " violent";
  stack.append(total, viol);
  const label = document.createElement("div");
  label.textContent = y.year + (y.year === "2026" ? "*" : "");
  label.style.marginTop = "4px";
  const count = document.createElement("div");
  count.textContent = y.total.toLocaleString();
  count.style.color = "var(--muted)";
  col.append(count, stack, label);
  years.append(col);
}
const note = document.createElement("div");
note.className = "legend"; note.textContent = "* 2026 is partial, through Dec. 26.";
years.parentElement.append(note);

const clusters = DATA.clusters.filter(c => c.count > 0).sort((a, b) => b.count - a.count);
const maxC = clusters[0].count;
const list = document.getElementById("clusters");
function render(q) {
  list.innerHTML = "";
  const term = q.trim().toLowerCase();
  for (const c of clusters) {
    const hay = (c.name + " " + c.area).toLowerCase();
    if (term && !hay.includes(term)) continue;
    const row = document.createElement("div"); row.className = "row";
    const label = document.createElement("div"); label.className = "label";
    label.textContent = c.area || c.name; label.title = c.name + ": " + c.area;
    const barWrap = document.createElement("div");
    const bar = document.createElement("div"); bar.className = "bar";
    bar.style.width = (100 * c.count / maxC) + "%";
    barWrap.append(bar);
    const num = document.createElement("div"); num.className = "num";
    num.textContent = c.count.toLocaleString();
    row.append(label, barWrap, num);
    list.append(row);
  }
}
document.getElementById("filter").addEventListener("input", e => render(e.target.value));
render("");
</script></body></html>
"""

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", json.dumps(data)))
print("wrote", OUT, "clusters:", len(data["clusters"]))
