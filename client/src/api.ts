// Único punto que habla con el backend: todo pasa por el gateway.
const BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export interface Column {
  name: string;
  unique_count: number;
  is_label_candidate: boolean;
}
export interface Dataset {
  id: string;
  name: string;
  row_count: number;
  columns: Column[];
  created_at: string;
}
export interface Metrics {
  examples: number;
  accuracy: number | null;
  f1_macro: number | null;
  test_examples?: number;
  device?: "cpu" | "cuda"; // dispositivo realmente usado
}
export type JobStatus = "queued" | "running" | "done" | "failed";
export interface Job {
  id: string;
  status: JobStatus;
  dataset_id: string;
  text_column: string;
  label_column: string;
  algorithm: string;
  device: string;
  metrics: Metrics | null;
  error: string | null;
  created_at: string;
}
export interface Model {
  id: string;
  labels: string[];
  metrics: Metrics | null;
  created_at: string;
}
export interface Prediction {
  label: string;
  confidence: number;
  scores: { label: string; score: number }[];
}

/** FastAPI devuelve `detail` como texto o como lista de errores de validación. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((e) => e.msg).join(". ");
  return `Error ${status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch {
    throw new Error("No se pudo conectar con el servidor. ¿Está levantado el backend?");
  }
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new Error(errorMessage(body, response.status));
  return body as T;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  datasets: () => request<Dataset[]>("/datasets?limit=200"),
  uploadDataset: (file: File, name: string) => {
    const form = new FormData();
    form.append("file", file);
    if (name.trim()) form.append("name", name.trim());
    return request<Dataset>("/datasets", { method: "POST", body: form });
  },
  deleteDataset: (id: string) => request<void>(`/datasets/${id}`, { method: "DELETE" }),
  jobs: () => request<Job[]>("/jobs?limit=200"),
  createJob: (job: { dataset_id: string; text_column: string; label_column: string; algorithm: string; device: string }) =>
    request<Job>("/jobs", json(job)),
  models: () => request<Model[]>("/models?limit=200"),
  predict: (id: string, text: string) => request<Prediction>(`/models/${id}/predict`, json({ text })),
};
