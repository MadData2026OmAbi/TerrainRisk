import type { FeatureCollection } from "geojson";
import type {
  GeocodeResponse,
  ReportRequest,
  ReportResponse,
  ScoreResponse,
} from "./types";

const API = "/v1";

export async function geocode(
  address: string,
  signal?: AbortSignal
): Promise<GeocodeResponse> {
  const t0 = performance.now();
  const res = await fetch(`${API}/geocode`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ address }),
    signal,
  });
  const text = await res.text();
  const ms = Math.round(performance.now() - t0);
  if (!res.ok) {
    console.error(`[TerrainRisk api] geocode error after ${ms}ms`, res.status, text);
    throw new Error(text);
  }
  const data = JSON.parse(text) as GeocodeResponse;
  console.log(`[TerrainRisk api] geocode OK in ${ms}ms`, data?.lat, data?.lon);
  return data;
}

export async function score(
  params: {
    lat: number;
    lon: number;
    formatted?: string;
  },
  signal?: AbortSignal
): Promise<ScoreResponse> {
  const url = `${API}/score`;
  const t0 = performance.now();
  console.log("[TerrainRisk api] score request", url, params);
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    signal,
  });
  const text = await res.text();
  const ms = Math.round(performance.now() - t0);
  if (!res.ok) {
    console.error(`[TerrainRisk api] score error after ${ms}ms`, res.status, text);
    throw new Error(text || `Score failed ${res.status}`);
  }
  const data = JSON.parse(text) as ScoreResponse;
  console.log(`[TerrainRisk api] score response ${res.status} in ${ms}ms`, data?.overall);
  return data;
}

export function layerUrl(
  layerId: "fire_zone" | "flood_zone",
  lat: number,
  lon: number,
  scoreValue: number
): string {
  return `${API}/layers/${layerId}?lat=${lat}&lon=${lon}&score=${scoreValue}`;
}

export async function fetchLayerGeoJSON(
  layerId: "fire_zone" | "flood_zone",
  lat: number,
  lon: number,
  scoreValue: number
): Promise<FeatureCollection> {
  const url = layerUrl(layerId, lat, lon, scoreValue);
  const res = await fetch(url);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function report(payload: ReportRequest): Promise<ReportResponse> {
  const res = await fetch(`${API}/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
