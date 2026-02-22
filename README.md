# Maddata - TerrainRisk Monorepo

Monorepo for TerrainRisk:
- Address risk scoring (fire/flood/earthquake + PDF report)
- Earthquake risk map

## Structure

- `apps/api`: FastAPI backend
- `apps/web`: React + TypeScript frontend (Vite)

## Quick start

Backend:

```bash
cd apps/api
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload --port 8000
```

Frontend (second terminal):

```bash
cd apps/web
npm install
npm run dev
```

Open:
- Address Risk: `http://localhost:5173/`
- Earthquake Risk: `http://localhost:5173/earthquake`
- County Risk Map: `http://localhost:5173/county-risk` (perils, time slider; map is built from `../insurance_pure_premium`)

## API overview

- `POST /v1/geocode`
- `POST /v1/score`
- `GET /v1/layers/{fire_zone|flood_zone}`
- `POST /v1/report`

Earthquake:
- `GET /api/faults`
- `GET /api/eq/events`
- `GET /api/eq/grid`
- `GET /api/eq/point`

**County Risk Map:** The page at `/county-risk` embeds a static HTML map built from the `insurance_pure_premium` project. After rebuilding that map, copy it into TerrainRisk: from `insurance_pure_premium` run `python scripts/copy_risk_map_to_terrarisk.py`.

**Scoring with county data:** `POST /v1/score` uses county risk map data when available. (Lat, lon) is reverse-geocoded to county FIPS (Census API); that county’s peril scores (hail, wind, tornado, storm flood, wildfire, NFHL flood, winter) plus earthquake are combined into an overall score. To feed the latest map data into scoring, from `insurance_pure_premium` run: `python export_county_json.py`, then `python scripts/copy_county_data_to_terrarisk.py`. Restart the API so it loads the new JSON.
