// Тонкий клієнт до REST API бекенду (/api/v1). Типи віддзеркалюють app/schemas.py.

export type Classification = "public" | "internal" | "confidential" | "restricted";

export interface AssetSummary {
  id: number;
  name: string;
  qualified_name: string;
  asset_type: string;
  classification: Classification;
  contains_pii: boolean;
  domain_id: number | null;
  owner_id: number | null;
  steward_id: number | null;
  tags: string[];
  updated_at: string;
}

export interface Column {
  id: number;
  name: string;
  data_type: string | null;
  description: string | null;
  is_pii: boolean;
}

export interface Asset extends AssetSummary {
  description: string | null;
  source_id: number | null;
  columns: Column[];
  glossary_term_ids: number[];
}

export interface Term {
  id: number;
  name: string;
  definition: string;
  status: "draft" | "approved" | "deprecated";
  synonyms: string[];
  domain_id: number | null;
}

export interface Domain {
  id: number;
  name: string;
}

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: string;
}

export interface LineageGraph {
  nodes: AssetSummary[];
  edges: { id: number; upstream_id: number; downstream_id: number; transformation: string | null }[];
}

export interface QualitySummary {
  rules: number;
  passed: number;
  failed: number;
  error: number;
  not_run: number;
  score: number | null;
}

async function get<T>(path: string, params?: Record<string, string | undefined>): Promise<T> {
  const qs = new URLSearchParams();
  Object.entries(params ?? {}).forEach(([k, v]) => v && qs.set(k, v));
  const res = await fetch(`/api/v1${path}${qs.size ? `?${qs}` : ""}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

export const api = {
  assets: (params: { q?: string; domain_id?: string; classification?: string }) =>
    get<AssetSummary[]>("/assets", params),
  asset: (id: number) => get<Asset>(`/assets/${id}`),
  quality: (id: number) => get<QualitySummary>(`/assets/${id}/quality`),
  lineage: (id: number) => get<LineageGraph>(`/lineage/assets/${id}`),
  glossary: () => get<Term[]>("/glossary"),
  domains: () => get<Domain[]>("/domains"),
  users: () => get<User[]>("/users"),
};
