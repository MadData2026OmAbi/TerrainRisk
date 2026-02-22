import { useEffect, useMemo, useState } from "react";
import { GeoJSON } from "react-leaflet";
import type { FeatureCollection, Feature } from "geojson";

const GEOJSON_URL = "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json";
const API = "/v1";

export const COUNTY_PERILS = [
  { key: "hail_risk_score", label: "Hail" },
  { key: "wind_risk_score", label: "Wind" },
  { key: "tornado_risk_score", label: "Tornado" },
  { key: "flood_risk_score", label: "Storm Flood" },
  { key: "wildfire_risk_score", label: "Wildfire" },
  { key: "nfhl_flood_risk_score", label: "NFHL Flood" },
  { key: "winter_risk_score", label: "Winter" },
] as const;

function scoreToColor(score: number | null | undefined): string {
  if (score == null || Number.isNaN(score)) return "#e0e0e0";
  const s = Math.max(0, Math.min(100, score));
  if (s <= 20) return "#d4edda";
  if (s <= 40) return "#fff3cd";
  if (s <= 60) return "#ffeaa7";
  if (s <= 80) return "#fdbb84";
  return "#d73027";
}

function getScoreForCounty(
  rec: Record<string, unknown>,
  selectedPerils: string[],
  projection: Record<string, { past_5yr?: number; modeled_now?: number; future_5yr?: number }> | null,
  timeOffset: number,
  fips: string
): number | null {
  if (selectedPerils.length === 0) return null;
  
  if (timeOffset !== 0 && projection && projection[fips]) {
    const p = projection[fips];
    if (timeOffset < 0) {
      const frac = Math.abs(timeOffset) / 5;
      return (p.past_5yr ?? 0) + frac * ((p.modeled_now ?? 0) - (p.past_5yr ?? 0));
    }
    const frac = timeOffset / 5;
    return (p.modeled_now ?? 0) + frac * ((p.future_5yr ?? 0) - (p.modeled_now ?? 0));
  }
  
  const vals = selectedPerils
    .map((k) => rec[k])
    .filter((v): v is number => typeof v === "number" && !Number.isNaN(v));
  if (vals.length === 0) return null;
  return vals.reduce((a, b) => a + b, 0) / vals.length;
}

export interface CountyRiskLayerProps {
  selectedPerils: string[];
  usePercentile: boolean;
  timeOffset: number;
}

export function CountyRiskLayer({ selectedPerils, usePercentile, timeOffset }: CountyRiskLayerProps) {
  const [geojson, setGeojson] = useState<FeatureCollection | null>(null);
  const [scores, setScores] = useState<Record<string, Record<string, unknown>>>({});
  const [projection, setProjection] = useState<Record<string, { past_5yr?: number; modeled_now?: number; future_5yr?: number }> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      fetch(GEOJSON_URL).then((r) => r.json()),
      fetch(`${API}/county_risk_scores`).then((r) => (r.ok ? r.json() : {})),
      fetch(`${API}/county_projection`).then((r) => (r.ok ? r.json() : {})),
    ])
      .then(([geo, sc, proj]) => {
        if (!cancelled) {
          setGeojson(geo as FeatureCollection);
          setScores((sc as Record<string, Record<string, unknown>>) || {});
          setProjection(proj && Object.keys(proj).length > 0 ? (proj as Record<string, { past_5yr?: number; modeled_now?: number; future_5yr?: number }>) : null);
        }
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load county layer");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const fipsToScore = useMemo(() => {
    const out: Record<string, number> = {};
    for (const fips of Object.keys(scores)) {
      const rec = scores[fips];
      const s = getScoreForCounty(rec, selectedPerils, projection, timeOffset, fips);
      if (s != null) out[fips] = s;
    }
    return out;
  }, [scores, selectedPerils, projection, timeOffset]);

  const fipsToPercentile = useMemo(() => {
    if (!usePercentile) return null;
    const arr = Object.entries(fipsToScore).map(([f, s]) => ({ fips: f, score: s }));
    arr.sort((a, b) => a.score - b.score);
    const n = arr.length;
    const out: Record<string, number> = {};
    for (let i = 0; i < n; i++) {
      out[arr[i].fips] = n <= 1 ? 100 : (i / (n - 1)) * 100;
    }
    return out;
  }, [fipsToScore, usePercentile]);

  const getDisplayScore = (fips: string): number | null => {
    if (fipsToPercentile != null) return fipsToPercentile[fips] ?? null;
    return fipsToScore[fips] ?? null;
  };

  if (loading || error || !geojson) {
    return null;
  }

  const style = (feature?: { id?: string }) => {
    const fips = feature?.id != null ? String(feature.id).padStart(5, "0") : "";
    const score = getDisplayScore(fips);
    return {
      fillColor: scoreToColor(score),
      weight: 1,
      opacity: 0.5,
      color: "#333",
      fillOpacity: 0.6,
    };
  };

  return (
    <GeoJSON
      key={`${selectedPerils.join(",")}-${usePercentile}-${timeOffset}`}
      data={geojson}
      style={style}
      onEachFeature={(feature: Feature, layer) => {
        const fips = (feature.id != null ? String(feature.id).padStart(5, "0") : "") as string;
        const rec = scores[fips];
        const score = getDisplayScore(fips);
        const name = rec && (rec.county_name != null || rec.state != null)
          ? `${rec.county_name ?? ""}${rec.state ? `, ${rec.state}` : ""}`.trim()
          : fips;
        const scaleNote = usePercentile ? " (percentile)" : "";
        layer.bindTooltip(
          `${name} — Risk: ${score != null ? score.toFixed(0) : "—"}/100${scaleNote}`,
          { sticky: true }
        );
      }}
    />
  );
}
