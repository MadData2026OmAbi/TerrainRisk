# TerrainRisk: Factors We Assess

Every factor is scored 0–100 unless noted. The overall risk score is the **mean** of all hazard scores. Tier: **Low** (&lt;33), **Medium** (33–65), **High** (≥66). **Sustainability** = 100 − 0.7×overall + 8 (capped 0–100).

---

## 1. County-level perils (from county risk map)

These come from the insurance pipeline: **NOAA Storm Events** (2000–2025), **FEMA NRI** (flood/wildfire), and (when available) the **Winter model** (WinterModelPredictor). Your address is reverse-geocoded to a county (FIPS); that county’s precomputed scores are used.

| Factor | What we assess | Data source | Scale |
|--------|----------------|-------------|--------|
| **Hail** | Hail risk score from event rate × impact | NOAA Storm Events, county aggregation | 0–100 |
| **Wind** | Wind risk score from event rate × impact | NOAA Storm Events | 0–100 |
| **Tornado** | Tornado risk score from event rate × impact | NOAA Storm Events | 0–100 |
| **Storm flood** | Flood risk from storm-event flood rate × impact | NOAA Storm Events | 0–100 |
| **Wildfire** | Wildfire risk (likelihood × impact) | FEMA NRI county | 0–100 |
| **NFHL flood** | Flood risk from National Flood Hazard Layer / NRI | FEMA NRI county | 0–100 |
| **Winter** | Winter hazard index (WHI) | WinterModelPredictor (Midwest/counties with data) | 0–100; no data → not included |

**Fire** (in UI) = Wildfire score. **Flood** (in UI) = average of NFHL flood and Storm flood when both exist, else whichever is present.

---

## 2. Earthquake

Computed per (lat, lon), not by county.

| Factor | What we assess | Data source | Scale |
|--------|----------------|-------------|--------|
| **S_fault** | Proximity to known faults (distance-based) | USGS fault data, precomputed grid | 0–1 |
| **S_seis** | Local seismicity (historical events in radius) | USGS earthquake catalog, 30 years, M≥4 | 0–1 |
| **S_eq** | Combined earthquake hazard (S_fault and S_seis) | Derived from above | 0–1 |
| **Earthquake score** | Same hazard expressed as 0–100 | S_eq × 100 | 0–100 |

---

## 3. Derived outputs

| Factor | What it is | Formula / logic |
|--------|------------|------------------|
| **Overall** | Single risk number for the location | Mean of all hazard scores (county perils + earthquake) |
| **Tier** | Risk band | Low &lt; 33, Medium 33–65, High ≥ 66 |
| **Sustainability** | Inverse of risk, adjusted | max(0, min(100, 100 − 0.7×overall + 8)) |

---

## 4. Example case

**Address:** 2822 170th Ave SE, 98008 (Bellevue / King County, WA)

| Factor | Example value | Note |
|--------|----------------|------|
| Overall | 18/100 | Low tier |
| Fire (wildfire) | 17/100 | From NRI/wildfire for King County |
| Flood score | 14/100 | From NFHL + storm flood for county |
| Flood likelihood | 14/100 | Same 0–100 scale as flood score |
| Earthquake | 89/100 | High: S_fault=0.99 (near faults), S_seis=0.00 |
| Sustainability | 95/100 | High because overall risk is low |
| Hail | ~low | From NOAA for King County |
| Wind | ~low–mid | From NOAA |
| Tornado | ~low | From NOAA |
| Storm flood | ~low | From NOAA |
| NFHL flood | 16/100 | From NRI |
| Winter | — | No winter data for this county (gray on map) |

**Why earthquake is high here:** Pacific Northwest is close to active faults (e.g. Seattle fault, Cascadia). **S_fault** is high; **S_seis** can be low if no large recent events in the search radius. The **feature set** in the UI lists every hazard key and value returned for this address (fire, flood, earthquake, hail, wind, tornado, storm_flood, wildfire, nfhl_flood, winter when present).

---

## 5. Fallback when county data is missing

If the address is outside the US or the county is not in our county risk dataset, we fall back to:

- **Fire / Flood:** AlphaEarth (satellite-embedding similarity to fire-prone vs flood-prone prototypes), 0–100 each.
- **Earthquake:** Same as above (fault + seismicity).
- **Overall / Tier / Sustainability:** Same formulas using fire + flood + earthquake only.

No hail, wind, tornado, storm flood, wildfire, NFHL flood, or winter in fallback mode.
