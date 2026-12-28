"""Score walking routes by nearby violent night-time incidents.

Usage:
    python3 scripts/route_score.py routes.json

routes.json maps route names to lists of [lat, lon] vertices, e.g.
    {"Route A": [[38.90, -77.03], [38.91, -77.02]], "Route B": [...]}

Lower score = fewer recent violent night-time incidents near the route.
The score is incidents within RADIUS_M of the route, per km walked.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POINTS = ROOT / "results" / "violent_night_2025_2026.geojson"
RADIUS_M = 30          # about 100 feet
STEP_M = 10            # sample the route every 10 m


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def load_points():
    geo = json.loads(POINTS.read_text())
    return [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0])
            for f in geo["features"]]


def resample(vertices):
    """Yield points every STEP_M metres along the polyline."""
    out = []
    for (la1, lo1), (la2, lo2) in zip(vertices, vertices[1:]):
        seg = haversine_m(la1, lo1, la2, lo2)
        n = max(1, int(seg // STEP_M))
        for i in range(n):
            t = i / n
            out.append((la1 + (la2 - la1) * t, lo1 + (lo2 - lo1) * t))
    if vertices:
        out.append(tuple(vertices[-1]))
    return out


def length_m(vertices):
    return sum(haversine_m(a, b, c, d) for (a, b), (c, d) in zip(vertices, vertices[1:]))


def score(vertices, points):
    samples = resample(vertices)
    # incidents touched by the route (each counted once)
    hit = set()
    for i, (la, lo) in enumerate(points):
        for slat, slon in samples:
            if abs(la - slat) > 0.0005 or abs(lo - slon) > 0.0007:
                continue  # cheap bounding-box skip, about 50 m
            if haversine_m(la, lo, slat, slon) <= RADIUS_M:
                hit.add(i)
                break
    km = max(length_m(vertices) / 1000, 0.001)
    return len(hit), round(len(hit) / km, 2)


if __name__ == "__main__":
    routes = json.loads(Path(sys.argv[1]).read_text())
    pts = load_points()
    results = {name: score(v, pts) for name, v in routes.items()}
    for name, (count, per_km) in sorted(results.items(), key=lambda kv: kv[1][1]):
        print(f"{name}: {count} incidents near route, {per_km} per km")
