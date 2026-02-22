import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { GeoJSON, MapContainer, Marker, Popup, TileLayer, useMap, ZoomControl } from "react-leaflet";
import L from "leaflet";
import type { LatLngExpression } from "leaflet";
import { geocode, report, score } from "./api";
import type { GeocodeResponse, ScoreResponse } from "./types";
import { FireZoneLayer } from "./FireZoneLayer";
import { FloodZoneLayer } from "./FloodZoneLayer";
import { CountyRiskLayer, COUNTY_PERILS } from "./CountyRiskLayer";
import { fetchFaults } from "./earthquake-api";
import "leaflet/dist/leaflet.css";

const defaultCenter: LatLngExpression = [40.7, -74.0];

const GOOGLE_MAPS_STATIC_KEY = "AIzaSyDGxiI1nIPZIUZju4VbWbLkaYcBE2O0IRQ";

function buildStaticSatelliteUrl(
  lat: number,
  lng: number,
  opts: { zoom?: number; size?: number; scale?: number } = {}
) {
  const { zoom = 20, size = 520, scale = 2 } = opts;
  return (
    "https://maps.googleapis.com/maps/api/staticmap" +
    `?center=${lat},${lng}&zoom=${zoom}&size=${size}x${size}&scale=${scale}` +
    "&maptype=satellite" +
    `&key=${GOOGLE_MAPS_STATIC_KEY}`
  );
}

function ChangeView({ center, zoom }: { center: LatLngExpression; zoom: number }) {
  const map = useMap();
  const c: [number, number] = Array.isArray(center)
    ? [Number(center[0]), Number(center[1])]
    : [center.lat, center.lng];
  useEffect(() => {
    map.setView(c, zoom);
  }, [map, c[0], c[1], zoom]);
  return null;
}

function DefaultMarkerIcon() {
  const icon = L.icon({
    iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
    iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
    shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
    iconSize: [25, 41],
    iconAnchor: [12, 41],
  });
  L.Marker.prototype.options.icon = icon;
  return null;
}

function MapResizeOnMount() {
  const map = useMap();
  useEffect(() => {
    const t = setTimeout(() => map.invalidateSize(), 150);
    return () => clearTimeout(t);
  }, [map]);
  return null;
}

export function AddressRiskPage() {
  const [address, setAddress] = useState("");
  const [loadingAddress, setLoadingAddress] = useState(false);
  const [loadingScore, setLoadingScore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [center, setCenter] = useState<LatLngExpression>(defaultCenter);
  const [location, setLocation] = useState<GeocodeResponse | null>(null);
  const [scoreData, setScoreData] = useState<ScoreResponse | null>(null);
  const [showFireZone, setShowFireZone] = useState(false);
  const [showFloodZone, setShowFloodZone] = useState(false);
  const [showFaultLines, setShowFaultLines] = useState(false);
  const [showCountyRisk, setShowCountyRisk] = useState(false);
  const [countyRiskPerils, setCountyRiskPerils] = useState<string[]>(() => COUNTY_PERILS.map((p) => p.key));
  const [countyRiskPercentile, setCountyRiskPercentile] = useState(true);
  const [countyRiskTimeOffset, setCountyRiskTimeOffset] = useState(0);
  const [faultLines, setFaultLines] = useState<GeoJSON.FeatureCollection | null>(null);
  const [faultLoading, setFaultLoading] = useState(false);
  const [faultError, setFaultError] = useState<string | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      searchAbortRef.current?.abort();
    };
  }, []);

  const runSearch = useCallback(async () => {
    if (!address.trim()) return;
    searchAbortRef.current?.abort();
    searchAbortRef.current = new AbortController();
    const signal = searchAbortRef.current.signal;

    setLoadingAddress(true);
    setLoadingScore(false);
    setError(null);
    setScoreData(null);

    const t0 = performance.now();
    const log = (msg: string, data?: unknown) => {
      const ms = Math.round(performance.now() - t0);
      console.log(`[TerrainRisk] [+${ms}ms]`, msg, data ?? "");
    };
    const logErr = (msg: string, e: unknown) => {
      const ms = Math.round(performance.now() - t0);
      console.error(`[TerrainRisk] [+${ms}ms]`, msg, e instanceof Error ? { name: e.name, message: e.message } : e);
    };

    try {
      log("Geocode start", { address: address.trim() });
      const geo = await geocode(address.trim(), signal);
      if (signal.aborted) {
        log("Geocode aborted");
        return;
      }
      log("Geocode OK", { lat: geo.lat, lon: geo.lon });
      setLocation(geo);
      setCenter([geo.lat, geo.lon]);
      setLoadingAddress(false);
      setLoadingScore(true);

      log("Score request start", { lat: geo.lat, lon: geo.lon });
      score({ lat: geo.lat, lon: geo.lon, formatted: geo.formatted }, signal)
        .then((sc) => {
          if (signal.aborted) {
            log("Score response ignored (aborted)");
            return;
          }
          log("Score OK → done", { overall: sc?.overall, tier: sc?.tier });
          setScoreData(sc);
        })
        .catch((e) => {
          logErr("Score failed", e);
          if (!signal.aborted && e?.name !== "AbortError") setError(e instanceof Error ? e.message : "Risk scoring failed");
        })
        .finally(() => {
          if (!signal.aborted) setLoadingScore(false);
          log("Score request finished");
        });
    } catch (e) {
      logErr("Geocode or runSearch failed", e);
      if (signal.aborted || e?.name === "AbortError") return;
      setError(e instanceof Error ? e.message : "Request failed");
      setLoadingAddress(false);
    }
  }, [address]);

  const downloadPdf = useCallback(async () => {
    if (!location || !scoreData) return;
    setError(null);
    try {
      const { pdf_url } = await report({
        lat: location.lat,
        lon: location.lon,
        formatted: location.formatted,
        scoreResponse: scoreData,
      });
      const base = import.meta.env.DEV ? "http://localhost:8000" : "";
      window.open(`${base}${pdf_url}`, "_blank");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Report failed");
    }
  }, [location, scoreData]);

  useEffect(() => {
    if (!showFaultLines || faultLines) return;
    setFaultLoading(true);
    setFaultError(null);
    fetchFaults()
      .then((fc) => setFaultLines(fc))
      .catch(() => setFaultError("Could not load fault lines"))
      .finally(() => setFaultLoading(false));
  }, [showFaultLines, faultLines]);

  return (
    <div style={{ display: "flex", flex: 1, minHeight: 0 }}>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <header className="panel" style={{ margin: 12, marginBottom: 0, padding: "14px 18px", display: "flex", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
          <input
            type="text"
            placeholder="Enter address"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runSearch()}
            className="input"
            style={{ flex: "1 1 220px", minWidth: 200, maxWidth: 400 }}
          />
          <button type="button" className="btn btn-primary" onClick={runSearch} disabled={loadingAddress || loadingScore}>
            {loadingAddress ? "Searching…" : loadingScore ? "Scoring…" : "Search"}
          </button>
          <div style={{ width: "1px", height: 24, background: "var(--color-border)", margin: "0 4px" }} />
          <div style={{ display: "flex", flexWrap: "wrap", gap: "10px 14px", alignItems: "center" }}>
            <span className="text-muted" style={{ fontWeight: 600, marginRight: 4 }}>Layers</span>
            <label className="checkbox-wrap">
              <input type="checkbox" checked={showFireZone} onChange={(e) => setShowFireZone(e.target.checked)} />
              Fire zone
            </label>
            <label className="checkbox-wrap">
              <input type="checkbox" checked={showFloodZone} onChange={(e) => setShowFloodZone(e.target.checked)} />
              Flood zone
            </label>
            <label className="checkbox-wrap">
              <input type="checkbox" checked={showFaultLines} onChange={(e) => setShowFaultLines(e.target.checked)} />
              Fault lines
            </label>
            <label className="checkbox-wrap">
              <input type="checkbox" checked={showCountyRisk} onChange={(e) => setShowCountyRisk(e.target.checked)} />
              County risk
            </label>
            {showFaultLines && faultLoading && <span className="text-muted">Loading faults…</span>}
            {showFaultLines && faultError && <span style={{ color: "var(--color-danger)", fontSize: 12 }}>{faultError}</span>}
          </div>
        </header>
        {error && <div className="alert alert-error" style={{ margin: "12px 12px 0" }}>{error}</div>}
        {loadingScore && (
          <div className="alert alert-info" style={{ margin: "12px 12px 0" }}>
            Location found. Computing risk score…
          </div>
        )}
        <div style={{ flex: 1, minHeight: 0, position: "relative" }}>
          {showCountyRisk && (
            <div className="map-overlay">
              <h3>Perils</h3>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 14px", marginBottom: 12 }}>
                {COUNTY_PERILS.map(({ key, label }) => (
                  <label key={key} className="checkbox-wrap">
                    <input
                      type="checkbox"
                      checked={countyRiskPerils.includes(key)}
                      onChange={(e) => {
                        if (e.target.checked) setCountyRiskPerils((p) => [...p, key]);
                        else setCountyRiskPerils((p) => p.filter((k) => k !== key));
                      }}
                    />
                    {label}
                  </label>
                ))}
              </div>
              <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
                <button type="button" className="btn btn-secondary" style={{ fontSize: 12, padding: "6px 12px" }} onClick={() => setCountyRiskPerils(COUNTY_PERILS.map((p) => p.key))}>
                  All
                </button>
                <button type="button" className="btn btn-ghost" style={{ fontSize: 12, padding: "6px 12px" }} onClick={() => setCountyRiskPerils([])}>
                  Clear
                </button>
              </div>
              <label className="checkbox-wrap" style={{ marginTop: 8 }}>
                <input type="checkbox" checked={countyRiskPercentile} onChange={(e) => setCountyRiskPercentile(e.target.checked)} />
                Percentile scale
              </label>
              <div className="divider" />
              <div className="text-muted" style={{ marginBottom: 4 }}>Time: 5y ago → Now → 5y future</div>
              <input
                type="range"
                min={-5}
                max={5}
                value={countyRiskTimeOffset}
                onChange={(e) => setCountyRiskTimeOffset(Number(e.target.value))}
                style={{ width: "100%", marginTop: 4, accentColor: "var(--color-primary)" }}
              />
              <div className="text-muted" style={{ fontSize: 11, marginTop: 4 }}>
                {countyRiskTimeOffset < 0 ? `${countyRiskTimeOffset}y ago` : countyRiskTimeOffset === 0 ? "Now" : `+${countyRiskTimeOffset}y`}
              </div>
            </div>
          )}
          <MapContainer center={center} zoom={12} style={{ height: "100%", width: "100%", minHeight: 200 }} zoomControl={false}>
            <ZoomControl position="bottomright" />
            <ChangeView center={center} zoom={12} />
            <MapResizeOnMount />
            <DefaultMarkerIcon />
            <TileLayer
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            />
            {location && (
              <Marker position={[location.lat, location.lon]}>
                <Popup>{location.formatted}</Popup>
              </Marker>
            )}
            {showFireZone && location && scoreData && (
              <FireZoneLayer lat={location.lat} lon={location.lon} scoreValue={scoreData.hazards.fire} />
            )}
            {showFloodZone && location && scoreData && (
              <FloodZoneLayer lat={location.lat} lon={location.lon} scoreValue={scoreData.hazards.flood} />
            )}
            {showFaultLines && faultLines && (
              <GeoJSON
                data={faultLines as any}
                style={() => ({
                  color: "#d03e24",
                  weight: 2,
                  opacity: 0.9,
                })}
              />
            )}
            {showCountyRisk && (
              <CountyRiskLayer
                selectedPerils={countyRiskPerils}
                usePercentile={countyRiskPercentile}
                timeOffset={countyRiskTimeOffset}
              />
            )}
          </MapContainer>
        </div>
      </div>
      <aside className="sidebar">
        {scoreData ? (
          <>
            <div className="score-block">
              <h2 className="sidebar-title">Risk score</h2>
              <div style={{ display: "flex", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
                <span className="score-value">{scoreData.overall}/100</span>
                <span className={`tier-badge tier-${scoreData.tier.toLowerCase()}`}>{scoreData.tier}</span>
              </div>
              <div className="score-label">Overall risk</div>
            </div>
            <div>
              <div className="sidebar-section">Hazards</div>
              <p style={{ margin: "0 0 6px 0", fontSize: 14 }}><strong>Fire</strong> {scoreData.hazards.fire}/100</p>
              {scoreData.explain.per_hazard?.fire && <p className="text-muted" style={{ marginTop: 0, marginBottom: 10 }}>{scoreData.explain.per_hazard.fire}</p>}
              <p style={{ margin: "0 0 6px 0", fontSize: 14 }}><strong>Flood</strong> {scoreData.hazards.flood}/100</p>
              {scoreData.explain.per_hazard?.flood && <p className="text-muted" style={{ marginTop: 0, marginBottom: 10 }}>{scoreData.explain.per_hazard.flood}</p>}
              <p style={{ margin: "0 0 6px 0", fontSize: 14 }}><strong>Earthquake</strong> {scoreData.hazards.earthquake}/100</p>
              {scoreData.explain.per_hazard?.earthquake && <p className="text-muted" style={{ marginTop: 0, marginBottom: 0 }}>{scoreData.explain.per_hazard.earthquake}</p>}
              <p style={{ margin: "12px 0 0 0", fontSize: 14 }}><strong>Sustainability</strong> {scoreData.sustainability}/100</p>
              <p className="text-muted" style={{ marginTop: 8 }}>
                <Link to="/earthquake" className="link">View earthquake map</Link> — faults, heatmap, events
              </p>
            </div>
            <div>
              <div className="sidebar-section">Top factors</div>
              <ul style={{ margin: 0, paddingLeft: 20 }}>
                {scoreData.explain.top_factors.map((f, i) => (
                  <li key={i} style={{ marginBottom: 4 }}>{f.label}: {f.impact}</li>
                ))}
              </ul>
            </div>
            {scoreData.explain.narrative && (
              <div>
                <div className="sidebar-section">Why this score</div>
                <p style={{ fontSize: 13, color: "var(--color-text)", margin: 0, whiteSpace: "pre-wrap" }}>{scoreData.explain.narrative}</p>
              </div>
            )}
            <div>
              <div className="sidebar-section">Feature set</div>
              <div className="feature-set">
                {Object.entries(scoreData.hazards)
                  .filter(([, v]) => typeof v === "number")
                  .map(([key, value]) => (
                    <div key={key}>
                      {key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}: {value}/100
                    </div>
                  ))}
              </div>
            </div>
            {location && (
              <div>
                <div className="sidebar-section">Satellite view</div>
                <img
                  src={buildStaticSatelliteUrl(location.lat, location.lon, { size: 520, zoom: 20, scale: 2 })}
                  alt="Satellite view at address"
                  style={{ width: "100%", maxWidth: 520, borderRadius: "var(--radius-lg)", border: "1px solid var(--color-border)" }}
                />
                <p className="satellite-caption">
                  Imagery ©{new Date().getFullYear()} (copyright year; capture date not provided by API).
                </p>
              </div>
            )}
            <p className="text-muted" style={{ marginTop: 4 }}>{scoreData.explain.notes}</p>
            <button type="button" className="btn btn-primary" onClick={downloadPdf} style={{ marginTop: 8 }}>
              Download PDF report
            </button>
          </>
        ) : (
          <div className="panel" style={{ padding: 24, textAlign: "center" }}>
            <p className="text-muted" style={{ margin: 0 }}>
              {loadingScore ? "Scoring in progress…" : "Enter an address and search to see risk scores."}
            </p>
          </div>
        )}
      </aside>
    </div>
  );
}
