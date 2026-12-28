# Guardian Angle (concept)

Guardian Angle is a planning idea for choosing DC bars and restaurants that are safe to reach by public transit, and for a possible web app that helps you stay on well-lit, active routes after dark.

This repo started as a brainstorm. The original conversation is kept in [`docs/original-conversation.txt`](docs/original-conversation.txt).

## The guardian

Guardian Angle is the app's guide. It is a calm, watchful presence that helps you get from the Metro to the door and back without drama.

- **Role:** a route guide, not a companion. It suggests safer paths, explains why in one plain sentence, and then gets out of the way.
- **Voice:** short and reassuring. For example, "Take the lit avenue one block over," or "Good route. Stay on Wisconsin Ave." It never uses alarm language.
- **Signals:** a soft chime or double vibration, as in the design principles below. It speaks rarely, and only when a change matters.
- **Boundaries:** it does not track you beyond the trip, does not share location, and does not pretend to be a person. Users can switch the voice off and still get route scoring.
- **Emergencies:** it always points to 911 and does not try to handle an emergency itself.

## The problem

- A raw crime heatmap plots total incident counts, not risk per person. Busy areas like Downtown, Dupont Circle, and U Street glow red because many people pass through them.
- Crime reports mix very different events, from daytime shoplifting to late-night assaults. Lumping them together hides what matters for a night out.
- The riskiest part of a Metro-based night out is often the last-mile walk between the station and the venue, not the venue itself.

## Planning framework

Rather than asking "is this neighborhood red or green on a map," evaluate each bar or restaurant on:

| Factor | Question to ask |
|---|---|
| Direct rail access | Can you get there and back on one Metro line without a transfer? |
| Walk environment | Are the 2–4 blocks between the station exit and the door lined with open storefronts, apartments, and foot traffic? |
| Departure time | Does your return trip fall after roughly 11 PM, when risk and bar-closing crowds rise? |
| Price vs. environment | Price tier does not predict street safety. Check the block, not the menu. |

### Neighborhood tiers (from the brainstorm)

These are qualitative groupings from the conversation, not verified rankings.

1. **Safest all-around:** Cleveland Park / Woodley Park, Capitol Hill / Eastern Market, Foggy Bottom / West End. Restaurants sit near Metro entrances on well-lit avenues.
2. **High energy, smart walk:** Dupont Circle, 14th St / Logan Circle, The Wharf (promenade only). Stay on the main drags.
3. **Good food, transit friction:** Georgetown (no direct rail), Adams Morgan (10–15 minute uphill walk back to the Red Line).
4. **High-friction hubs:** Chinatown / Gallery Place, Columbia Heights. Strong transit connections, but plazas outside the stations see more late-night incidents. Better for early dinners.

### Practical rules

- Pick an anchor Metro line first, and prefer neighborhoods you can reach without transferring.
- Check the walk on Street View before you go.
- Treat hub stations as early-dinner destinations, and save late drinks for places where you can go straight from the door back to the platform.

## Possible app: "dim-street alert"

A web app that combines:

- **Street lighting:** DDOT's Street Lights dataset on Open Data DC, measuring the gap between working light poles.
- **Crime history:** MPD Crime Incidents datasets (2020–2026 on Open Data DC), weighted by recency and offense type.
- **Transit:** WMATA station entrance locations.

### Design principles

- **Require two signals at once.** Alert only when low lighting and elevated recent crime overlap after sunset.
- **Add a buffer and cooldown.** Use a small radius and a 3–5 minute cooldown so the app does not repeat itself on one street.
- **Prefer quiet cues.** Use a double vibration or a soft chime through earbuds, not a loud siren.
- **Prefer prevention to alarms.** Route you onto a lit avenue before you enter a dark block. This is more useful than an alert after you are already on one.

### Build levels (rough estimates)

| Level | What it is | Effort |
|---|---|---|
| 1. Prototype | Single HTML file, Leaflet.js, `navigator.geolocation.watchPosition()`, GeoJSON risk zones, Vibration API. Must be served over HTTPS (GitHub Pages or Netlify works). | About an afternoon |
| 2. Real data pipeline | Weekly script (Python or Node) that combines crime and streetlight data on a grid and exports a small GeoJSON file for the page to load. | About a weekend |
| 3. Pocket-ready app | Wrap in Capacitor or build in React Native / Flutter for background location and alerts with the screen locked. Smooth GPS drift in urban canyons. | A few weeks |

### Known limitation

A plain web app stops tracking when the phone locks, and iOS Safari restricts background geolocation for web apps. A reliable locked-screen alert needs a native wrapper. Keeping the screen awake with the Screen Wake Lock API is a workaround while walking.

## Open questions

- Which Metro line are you starting from, and what is your budget per person? That would narrow the list to specific venues and walking routes.
- Should the first version plan the safe route before you leave, or only give subtle alerts while you are already walking?

## Caveats

- Figures and tier rankings in the source conversation came from an AI chat and have **not been verified**. Check any crime rates against Open Data DC (opendata.dc.gov) and the MPD's own published data before relying on them.
- Crime statistics describe reported incidents. They do not measure how safe any individual visit will be.
- This is a planning aid, not a guarantee of safety. Trust your own judgment on the street, and in an emergency call 911.

## Sources referenced in the conversation

- Open Data DC: https://opendata.dc.gov
- Metropolitan Police Department (MPD) crime data via Open Data DC
- DDOT Street Lights dataset via Open Data DC

## Data and analysis

- `data/raw/`: source CSVs for bias crimes, juvenile arrests, and the 2024–2026 incident files.
- `data/processed/crime_2020_2026.csv`: one normalized dataset of 194,701 incidents for 2020–2026, built by `scripts/build_dataset.py`.
- `scripts/analyze.py` and `scripts/analyze_other.py`: produce the tables in `results/`.
- `results/REPORT.md`: written summary of findings and limitations.
- `results/violent_night_2025_2026.geojson`: 2,098 points of violent night-time incidents, for the map app.

Not in the repo: the 2020–2023 history export (about 160 MB per file, over GitHub's 100 MB file limit). `build_dataset.py` expects it at `/mnt/user-data/uploads/Crime_Incidents_-_2020.csv`. Its four copies were identical; each holds all years 2008–2026.

## Route scoring (prototype)

`scripts/route_score.py` scores candidate walking routes by the number of recent violent night-time incidents within about 100 feet of each route. Lower is safer.

Test: a route that runs through the densest incident cluster scored 15 incidents, against 1 for a route 0.8 km away.

Limits: it does not yet use streetlight data, and it needs a list of candidate routes as coordinates. Live routes would come from the Google Maps Directions API.

## Neighborhood names and lighting

- `results/violent_night_by_cluster_named.csv`: violent night-time incidents per cluster, 2020–2026, with neighborhood names from Open Data DC's Neighborhood Clusters file.
- `results/violent_night_lighting_by_cluster.csv`: for each cluster, how far incidents sit from the nearest active street light (from Street_Lights.csv).
- Finding: 99% of violent night-time incidents are within about 150 feet of an active light, so distance-to-light gaps alone do not separate safer from riskier blocks. Use lighting as a tiebreaker, not a filter.
- `Specialty_Lighting.csv` (guide signs, arches, building lights) is not street lighting and is not used.

## Route simulator (live page)

https://72tefarie-art.github.io/dc-nightlife-safety/simulator.html

A practice game for route choice. Each of 8 rounds shows three walking routes across a grid of DC. Pick one, and the page scores it by how many high-incident cells it crosses, using reported violent night-time incidents from 2025 and 2026. Lower risk earns more points, and the guardian explains the result. It shows no neighborhood names and is not a live safety signal.

The page needs GitHub Pages enabled for this repo (Settings → Pages → branch `main`, folder `/docs`). Source: `scripts/build_simulator.py`.
