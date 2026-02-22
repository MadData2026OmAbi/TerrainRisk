import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { fetchEqEvents, fetchEqGrid, fetchFaults } from "./earthquake-api";
import type { EqGridResponse } from "./earthquake-types";

const DEFAULT_CENTER: [number, number] = [-98, 39];
const DEFAULT_ZOOM = 4;
const LAMBDA_KM = 50;
const R_KM = 100;
const MIN_MAG = 4.0;
const YEARS = 30;
const EQ_VIEW_STATE_KEY = "terrainrisk.eq.viewstate";

function debounce<T extends (...args: any[]) => void>(fn: T, ms: number) {
  let timeout: number | undefined;
  return (...args: Parameters<T>) => {
    if (timeout !== undefined) window.clearTimeout(timeout);
    timeout = window.setTimeout(() => fn(...args), ms);
  };
}

function cellForZoom(zoom: number): number {
  if (zoom < 4) return 2.0;
  if (zoom < 6) return 1.0;
  if (zoom < 8) return 0.5;
  if (zoom < 10) return 0.25;
  if (zoom < 12) return 0.1;
  return 0.05;
}

function bboxFromMap(map: maplibregl.Map): string {
  const b = map.getBounds();
  return [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].join(",");
}

function geoJsonFromGrid(grid: EqGridResponse): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: grid.features,
  };
}

export function EarthquakeMap() {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showFaults, setShowFaults] = useState(false);
  const [faultMessage, setFaultMessage] = useState<string | null>(null);
  const [faultLoading, setFaultLoading] = useState(false);
  const [status, setStatus] = useState("");
  const faultsDataRef = useRef<GeoJSON.FeatureCollection | null>(null);
  const lastGridReqRef = useRef("");

  const loadGrid = useCallback(async (bbox: string, cell: number) => {
    const dedupeKey = `${bbox.split(",").map((v) => Number(v).toFixed(3)).join(",")}|${cell}`;
    if (dedupeKey === lastGridReqRef.current) return;
    lastGridReqRef.current = dedupeKey;

    setLoading(true);
    setError(null);
    setStatus(`Loading grid (cell=${cell})`);
    try {
      const grid = await fetchEqGrid({
        bbox,
        cell,
        lambda_km: LAMBDA_KM,
        r_km: R_KM,
        minMag: MIN_MAG,
        years: YEARS,
      });
      const map = mapRef.current;
      if (!map) return;
      const source = map.getSource("eq-grid");
      if (source) {
        (source as maplibregl.GeoJSONSource).setData(geoJsonFromGrid(grid));
      }
      setStatus(`Loaded ${grid.features.length} cells`);
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to load grid";
      setError(msg);
      setStatus(`Error: ${msg}`);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadEvents = useCallback(async (bbox: string) => {
    const end = new Date();
    const start = new Date();
    start.setFullYear(start.getFullYear() - YEARS);
    const startStr = start.toISOString().slice(0, 10);
    const endStr = end.toISOString().slice(0, 10);

    try {
      const events = await fetchEqEvents({
        start: startStr,
        end: endStr,
        minMag: MIN_MAG,
        bbox,
      });
      const map = mapRef.current;
      if (!map) return;
      const source = map.getSource("eq-events");
      if (source) {
        (source as maplibregl.GeoJSONSource).setData(events);
      }
    } catch {
      
    }
  }, []);

  const loadFaults = useCallback(async () => {
    const map = mapRef.current;
    if (!map) return;

    if (faultsDataRef.current) {
      const source = map.getSource("faults");
      if (source) (source as maplibregl.GeoJSONSource).setData(faultsDataRef.current);
      return;
    }

    setFaultLoading(true);
    setFaultMessage(null);
    setStatus("Loading faults");
    try {
      const fc = await fetchFaults();
      faultsDataRef.current = fc;
      const count = fc?.features?.length ?? 0;
      setFaultMessage(count === 0 ? "Fault data unavailable" : null);
      const source = map.getSource("faults");
      if (source) {
        (source as maplibregl.GeoJSONSource).setData(fc);
      }
      setStatus("Fault overlay ON");
    } catch {
      setFaultMessage("Fault data unavailable");
      setStatus("Fault load error");
    } finally {
      setFaultLoading(false);
    }
  }, []);

  const requestViewportData = useMemo(
    () =>
      debounce(() => {
        const map = mapRef.current;
        if (!map) return;
        const bbox = bboxFromMap(map);
        const zoom = map.getZoom();
        const cell = cellForZoom(zoom);
        loadGrid(bbox, cell);
        if (zoom >= 5) loadEvents(bbox);
      }, 250),
    [loadEvents, loadGrid]
  );

  useEffect(() => {
    if (!containerRef.current) return;
    let startCenter = DEFAULT_CENTER;
    let startZoom = DEFAULT_ZOOM;
    try {
      const raw = window.sessionStorage.getItem(EQ_VIEW_STATE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as { center?: [number, number]; zoom?: number };
        if (parsed.center && parsed.center.length === 2) {
          startCenter = parsed.center;
        }
        if (typeof parsed.zoom === "number" && Number.isFinite(parsed.zoom)) {
          startZoom = parsed.zoom;
        }
      }
    } catch {
      
    }

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          osm: {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: "OpenStreetMap",
          },
          "eq-grid": {
            type: "geojson",
            data: { type: "FeatureCollection", features: [] },
          },
          "eq-events": {
            type: "geojson",
            data: { type: "FeatureCollection", features: [] },
          },
          faults: {
            type: "geojson",
            data: { type: "FeatureCollection", features: [] },
          },
        },
        layers: [
          { id: "osm", type: "raster", source: "osm" },
          {
            id: "eq-heatmap",
            type: "heatmap",
            source: "eq-grid",
            paint: {
              "heatmap-weight": ["coalesce", ["get", "S_eq"], 0],
              "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 0, 0.8, 10, 2.0],
              "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 0, 8, 10, 30],
              "heatmap-opacity": ["interpolate", ["linear"], ["zoom"], 0, 0.8, 10, 0.6],
            },
          },
          {
            id: "eq-fault-proximity",
            type: "circle",
            source: "eq-grid",
            filter: [">=", ["get", "S_fault"], 0.6],
            paint: {
              "circle-radius": ["interpolate", ["linear"], ["zoom"], 3, 4, 8, 10, 12, 18],
              "circle-color": "rgba(255, 130, 56, 0.45)",
              "circle-stroke-width": 1,
              "circle-stroke-color": "rgba(183, 66, 24, 0.8)",
            },
            layout: { visibility: "none" },
          },
          {
            id: "eq-events-circles",
            type: "circle",
            source: "eq-events",
            minzoom: 5,
            paint: {
              "circle-radius": 4,
              "circle-color": "#e74c3c",
              "circle-stroke-width": 1,
              "circle-stroke-color": "#fff",
            },
          },
          {
            id: "fault-lines",
            type: "line",
            source: "faults",
            paint: {
              "line-color": "#d03e24",
              "line-width": ["interpolate", ["linear"], ["zoom"], 3, 1, 8, 2, 12, 3],
              "line-opacity": 0.9,
            },
            layout: { visibility: "none" },
          },
        ],
      },
      center: startCenter,
      zoom: startZoom,
    });
    mapRef.current = map;

    const resize = () => map.resize();
    requestAnimationFrame(resize);
    const t = setTimeout(resize, 100);
    window.addEventListener("resize", resize);

    const onMoveEnd = () => {
      requestViewportData();
      const center = map.getCenter();
      const zoom = map.getZoom();
      window.sessionStorage.setItem(
        EQ_VIEW_STATE_KEY,
        JSON.stringify({ center: [center.lng, center.lat], zoom })
      );
    };
    map.on("moveend", onMoveEnd);
    map.on("zoomend", onMoveEnd);
    map.on("load", () => requestViewportData());

    return () => {
      window.removeEventListener("resize", resize);
      clearTimeout(t);
      map.remove();
      mapRef.current = null;
    };
  }, [requestViewportData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const faultLineLayer = map.getLayer("fault-lines");
    const faultProxLayer = map.getLayer("eq-fault-proximity");

    if (showFaults) {
      loadFaults();
      if (faultLineLayer) map.setLayoutProperty("fault-lines", "visibility", "visible");
      if (faultProxLayer) map.setLayoutProperty("eq-fault-proximity", "visibility", "visible");
    } else {
      if (faultLineLayer) map.setLayoutProperty("fault-lines", "visibility", "none");
      if (faultProxLayer) map.setLayoutProperty("eq-fault-proximity", "visibility", "none");
      setStatus("Fault overlay OFF");
    }
  }, [showFaults, loadFaults]);

  return (
    <div style={{ display: "flex", flex: 1, minHeight: 0 }}>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <header className="panel" style={{ margin: 12, marginBottom: 0, padding: "14px 18px", display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
          <span style={{ fontWeight: 600, color: "var(--color-text)" }}>Earthquake risk</span>
          <label className="checkbox-wrap">
            <input type="checkbox" checked={showFaults} onChange={(e) => setShowFaults(e.target.checked)} />
            Fault lines & proximity
          </label>
          {showFaults && faultLoading && <span className="text-muted">Loading fault lines…</span>}
          {showFaults && !faultLoading && faultMessage && <span style={{ color: "var(--color-danger)", fontSize: 12 }}>{faultMessage}</span>}
          {loading && <span className="text-muted">Loading grid…</span>}
          {!!status && <span className="text-muted" style={{ fontSize: 12 }}>{status}</span>}
        </header>
        {error && <div className="alert alert-error" style={{ margin: "12px 12px 0" }}>{error}</div>}
        <div ref={containerRef} style={{ flex: 1, minHeight: 400, height: "100%" }} />
      </div>
      <aside className="sidebar" style={{ width: 320 }}>
        <h2 className="sidebar-title">Legend</h2>
        <p style={{ margin: "0 0 10px 0", fontSize: 14 }}><strong>Earthquake risk (S<sub>eq</sub>)</strong>: 0–1</p>
        <p className="text-muted" style={{ marginBottom: 10 }}>Heatmap: fault proximity + seismicity.</p>
        <p className="text-muted" style={{ marginBottom: 0 }}><strong>Fault highlight</strong> shows cells with S<sub>fault</sub> ≥ 0.6 when toggle is ON.</p>
        <div className="divider" />
        <p className="text-muted" style={{ fontSize: 12 }}>
          λ = {LAMBDA_KM} km, r = {R_KM} km, M ≥ {MIN_MAG}, {YEARS} years. Resolution adapts to zoom.
        </p>
      </aside>
    </div>
  );
}
