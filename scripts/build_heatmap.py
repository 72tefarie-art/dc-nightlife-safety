"""Build a private heat map of violent night-time incidents (2025-2026).

Writes private/heatmap.html. This folder is NOT served by GitHub Pages
(Pages serves docs/), so exact incident locations stay out of the public site.
Open the file in a browser; it loads Leaflet and leaflet-heat from cdnjs.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "results" / "violent_night_2025_2026.geojson"
OUT = ROOT / "private" / "heatmap.html"

geo = json.loads(GEO.read_text())
points = [[round(f["geometry"]["coordinates"][1], 5), round(f["geometry"]["coordinates"][0], 5)]
          for f in geo["features"]]

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Guardian Angle: violent night-time incidents, 2025-2026 (private)</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<style>
html,body{margin:0;height:100%;font:14px/1.4 system-ui,sans-serif}
#map{position:absolute;top:0;bottom:0;left:0;right:0}
#note{position:absolute;z-index:999;top:10px;left:50px;max-width:340px;background:#fff;padding:10px 12px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.2)}
</style></head>
<body>
<div id="note"><strong>Reported violent night-time incidents, 2025 to 2026</strong><br>
Homicide, sex abuse, assault with a dangerous weapon, and robbery, 11 PM to 7 AM shifts. Brighter areas have more reports. Busy areas show more reports because more people pass through them. Private: do not publish exact locations.</div>
<div id="map"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet.heat/0.2.0/leaflet-heat.js"></script>
<script>
const POINTS = __POINTS__;
const map = L.map("map").setView([38.9, -77.02], 12);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 18, attribution: "&copy; OpenStreetMap contributors"
}).addTo(map);
L.heatLayer(POINTS, {radius: 18, blur: 15, maxZoom: 15}).addTo(map);
</script></body></html>
"""

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(HTML.replace("__POINTS__", json.dumps(points)))
print("points:", len(points), "wrote", OUT)
