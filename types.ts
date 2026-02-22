export interface GeocodeResponse {
  lat: number;
  lon: number;
  formatted: string;
}

export interface FactorItem {
  label: string;
  impact: string;
}

export interface ExplainResponse {
  top_factors: FactorItem[];
  notes: string;
  per_hazard?: { fire?: string; flood?: string; earthquake?: string };
  narrative?: string;
}

export interface LayerRef {
  id: "fire_zone" | "flood_zone";
  type: string;
  url: string;
}

export interface ScoreResponse {
  overall: number;
  hazards: { fire: number; flood: number; earthquake: number };
  sustainability: number;
  tier: string;
  explain: ExplainResponse;
  layers: LayerRef[];
}

export interface ReportRequest {
  lat: number;
  lon: number;
  formatted?: string;
  scoreResponse: ScoreResponse;
}

export interface ReportResponse {
  pdf_url: string;
}
