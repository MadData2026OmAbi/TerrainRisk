import type { EqEventsResponse, EqGridResponse, FaultsGeoJSON } from "./earthquake-types";

const API = "/api";
const faultsCache: { data: FaultsGeoJSON | null; promise: Promise<FaultsGeoJSON> | null } = {
  data: null,
  promise: null,
};
const gridCache = new Map<string, Promise<EqGridResponse>>();
const eventsCache = new Map<string, Promise<EqEventsResponse>>();

export async function fetchFaults(): Promise<FaultsGeoJSON> {
  if (faultsCache.data) return faultsCache.data;
  if (faultsCache.promise) return faultsCache.promise;
  faultsCache.promise = fetch(`${API}/faults`)
    .then(async (res) => {
      if (!res.ok) throw new Error(await res.text());
      return res.json();
    })
    .then((data) => {
      faultsCache.data = data;
      return data;
    })
    .finally(() => {
      faultsCache.promise = null;
    });
  return faultsCache.promise;
}

export async function fetchEqEvents(params: {
  start: string;
  end: string;
  minMag: number;
  bbox: string;
}): Promise<EqEventsResponse> {
  const q = new URLSearchParams({
    start: params.start,
    end: params.end,
    minMag: String(params.minMag),
    bbox: params.bbox,
  });
  const key = q.toString();
  if (!eventsCache.has(key)) {
    eventsCache.set(
      key,
      fetch(`${API}/eq/events?${q}`).then(async (res) => {
        if (!res.ok) throw new Error(await res.text());
        return res.json();
      })
    );
  }
  return eventsCache.get(key)!;
}

export async function fetchEqGrid(params: {
  bbox: string;
  cell?: number;
  lambda_km?: number;
  r_km?: number;
  minMag?: number;
  years?: number;
}): Promise<EqGridResponse> {
  const q = new URLSearchParams({ bbox: params.bbox });
  if (params.cell != null) q.set("cell", String(params.cell));
  if (params.lambda_km != null) q.set("lambda_km", String(params.lambda_km));
  if (params.r_km != null) q.set("r_km", String(params.r_km));
  if (params.minMag != null) q.set("minMag", String(params.minMag));
  if (params.years != null) q.set("years", String(params.years));
  const key = q.toString();
  if (!gridCache.has(key)) {
    gridCache.set(
      key,
      fetch(`${API}/eq/grid?${q}`).then(async (res) => {
        if (!res.ok) throw new Error(await res.text());
        return res.json();
      })
    );
  }
  return gridCache.get(key)!;
}

export interface EqPointResponse {
  S_fault: number;
  S_seis: number;
  S_eq: number;
  earthquake_score: number;
}

export async function fetchEqPoint(params: { lat: number; lon: number }): Promise<EqPointResponse> {
  const q = new URLSearchParams({ lat: String(params.lat), lon: String(params.lon) });
  const res = await fetch(`${API}/eq/point?${q}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
