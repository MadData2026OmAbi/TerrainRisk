import type { FeatureCollection } from "geojson";

export type FaultsGeoJSON = FeatureCollection;

export type EqEventsResponse = FeatureCollection;

export interface EqGridFeature {
  type: "Feature";
  geometry: { type: "Point"; coordinates: [number, number] };
  properties: {
    S_fault: number;
    S_seis: number;
    S_eq: number;
  };
}

export interface EqGridResponse {
  cell: number;
  bbox: [number, number, number, number];
  features: EqGridFeature[];
}
