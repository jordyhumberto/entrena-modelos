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
  excluded_count: number;
  edited_count: number;
  created_at: string;
}
export interface DataRow {
  index: number;
  values: string[];
  excluded: boolean;
  originals: Record<string, string>; // celdas corregidas: columna -> valor original
}
export interface RowsPage {
  columns: string[];
  total: number;
  offset: number;
  limit: number;
  rows: DataRow[];
}
export type RowView = "all" | "included" | "excluded";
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

export interface FileSummary {
  classified: number;
  blank: number;
  kept: number;
  columnCreated: boolean;
}

export const api = {
  datasets: () => request<Dataset[]>("/datasets?limit=200"),
  uploadDataset: (file: File, name: string) => {
    const form = new FormData();
    form.append("file", file);
    if (name.trim()) form.append("name", name.trim());
    return request<Dataset>("/datasets", { method: "POST", body: form });
  },
  datasetRows: (id: string, p: { offset: number; limit: number; q: string; view: RowView }) =>
    request<RowsPage>(`/datasets/${id}/rows?` + new URLSearchParams({
      offset: String(p.offset), limit: String(p.limit), q: p.q, view: p.view })),
  dataset: (id: string) => request<Dataset>(`/datasets/${id}`),
  setExcluded: (id: string, rows: number[], excluded: boolean) =>
    request<{ excluded_count: number }>(`/datasets/${id}/exclusions`, json({ rows, excluded })),
  editCell: (id: string, row: number, column: string, value: string | null) =>
    request<{ edited_count: number }>(`/datasets/${id}/edits`, { ...json({ row, column, value }), method: "PUT" }),
  revertAllEdits: (id: string) =>
    request<{ edited_count: number }>(`/datasets/${id}/edits`, { method: "DELETE" }),
  restoreAll: (id: string) =>
    request<{ excluded_count: number }>(`/datasets/${id}/exclusions`, { method: "DELETE" }),
  deleteDataset: (id: string) => request<void>(`/datasets/${id}`, { method: "DELETE" }),
  jobs: () => request<Job[]>("/jobs?limit=200"),
  createJob: (job: { dataset_id: string; text_column: string; label_column: string; algorithm: string; device: string }) =>
    request<Job>("/jobs", json(job)),
  models: () => request<Model[]>("/models?limit=200"),
  classifyFile: async (id: string, file: File, textColumn: string, labelColumn: string) => {
    const form = new FormData();
    form.append("file", file);
    if (textColumn) form.append("text_column", textColumn);
    if (labelColumn) form.append("label_column", labelColumn);
    let response: Response;
    try {
      response = await fetch(`${BASE}/models/${id}/predict-file`, { method: "POST", body: form });
    } catch {
      throw new Error("No se pudo conectar con el servidor. ¿Está levantado el backend?");
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(errorMessage(body, response.status));
    }
    const header = (name: string) => Number(response.headers.get(name) ?? 0);
    const summary: FileSummary = {
      classified: header("X-Rows-Classified"), blank: header("X-Rows-Blank"), kept: header("X-Rows-Kept"),
      columnCreated: response.headers.get("X-Column-Created") === "true",
    };
    return { blob: await response.blob(), summary };
  },
  predict: (id: string, text: string) => request<Prediction>(`/models/${id}/predict`, json({ text })),
};
