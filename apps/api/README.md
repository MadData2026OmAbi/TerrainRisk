# TerrainRisk API

FastAPI backend: geocode (Nominatim), risk scoring, layer GeoJSON, PDF reports.

## Run

```bash
# Use py (Windows) or python -m if pip/uvicorn aren't on PATH
py -m pip install -r requirements.txt
py -m uvicorn main:app --reload
```

- API: http://localhost:8000
- Docs: http://localhost:8000/docs

CORS is enabled for `http://localhost:5173`.

**First-time setup (Earth Engine):**  
Install deps, then authenticate with project `internbit` (use `ee.cli`; the `earthengine` script may not be on PATH):

```bash
py -m pip install -r requirements.txt
python -m ee.cli authenticate --project internbit
```
