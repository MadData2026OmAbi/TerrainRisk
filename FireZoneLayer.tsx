import { useEffect, useState } from "react";
import { GeoJSON } from "react-leaflet";
import type { FeatureCollection } from "geojson";
import { fetchLayerGeoJSON } from "./api";

interface Props {
  lat: number;
  lon: number;
  scoreValue: number;
}

export function FireZoneLayer({ lat, lon, scoreValue }: Props) {
  const [data, setData] = useState<FeatureCollection | null>(null);
  useEffect(() => {
    let cancelled = false;
    fetchLayerGeoJSON("fire_zone", lat, lon, scoreValue).then((fc) => {
      if (!cancelled) setData(fc);
    });
    return () => { cancelled = true; };
  }, [lat, lon, scoreValue]);
  if (!data) return null;
  return (
    <GeoJSON
      data={data}
      style={{ color: "#c0392b", weight: 2, fillOpacity: 0.15 }}
    />
  );
}
