import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type Job, type JobStatus } from "../api";
import { useLoad } from "../hooks";
import { date, percent, suggestColumns } from "../util";

const STATUS: Record<JobStatus, string> = {
  queued: "En cola",
  running: "Entrenando",
  done: "Terminado",
  failed: "Fallido",
};

const pending = (job: Job) => job.status === "queued" || job.status === "running";

function describe(job: Job) {
  if (job.algorithm !== "transformer") return "Clásico";
  const used = job.metrics?.device;
  return used ? `Transformer (${used === "cuda" ? "GPU" : "CPU"})` : "Transformer";
}

export default function Trainings() {
  const datasets = useLoad(api.datasets);
  // Se refresca rápido mientras haya trabajos pendientes.
  const jobs = useLoad(api.jobs, (list) => (list.some(pending) ? 2000 : 10000));
  const [params] = useSearchParams();
  const [datasetId, setDatasetId] = useState(params.get("dataset") ?? "");
  const [chosen, setChosen] = useState<{ text?: string; label?: string }>({});
  const [algorithm, setAlgorithm] = useState("logreg");
  const [device, setDevice] = useState("auto");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const dataset = datasets.data?.find((d) => d.id === datasetId);
  const suggested = suggestColumns(dataset?.columns ?? []);
  const text = chosen.text ?? suggested.text;
  const label = chosen.label ?? suggested.label;
  const nameOf = (id: string) => datasets.data?.find((d) => d.id === id)?.name ?? "(borrado)";

  async function create(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem("");
    try {
      await api.createJob({ dataset_id: datasetId, text_column: text, label_column: label, algorithm,
        device: algorithm === "logreg" ? "cpu" : device });
      jobs.reload();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const columnSelect = (title: string, value: string, key: "text" | "label") => (
    <label>
      {title}
      <select value={value} onChange={(e) => setChosen({ ...chosen, [key]: e.target.value })}>
        {dataset?.columns.map((c) => <option key={c.name}>{c.name}</option>)}
      </select>
    </label>
  );

  return (
    <>
      <h1>Entrenamientos</h1>
      <form className="card" onSubmit={create}>
        <label>
          Datos
          <select required value={datasetId} onChange={(e) => { setDatasetId(e.target.value); setChosen({}); }}>
            <option value="">Elige un archivo…</option>
            {datasets.data?.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.row_count - d.excluded_count} filas{d.excluded_count ? `, ${d.excluded_count} excluidas` : ""}{d.edited_count ? `, ${d.edited_count} celdas corregidas` : ""})</option>)}
          </select>
        </label>
        {dataset && columnSelect("Columna del texto", text, "text")}
        {dataset && columnSelect("Columna de la etiqueta", label, "label")}
        <label>
          Algoritmo
          <select value={algorithm} onChange={(e) => setAlgorithm(e.target.value)}>
            <option value="logreg">Clásico (rápido, solo CPU)</option>
            <option value="transformer">Transformer (más lento, entiende mejor el texto)</option>
          </select>
        </label>
        {algorithm === "transformer" && (
          <label>
            Dispositivo
            <select value={device} onChange={(e) => setDevice(e.target.value)}>
              <option value="auto">Automático (GPU si la hay)</option>
              <option value="gpu">GPU</option>
              <option value="cpu">CPU</option>
            </select>
          </label>
        )}
        <button disabled={busy || !dataset || text === label}>{busy ? "Enviando…" : "Entrenar"}</button>
      </form>
      {(problem || jobs.error || datasets.error) && (
        <p className="error" role="alert">{problem || jobs.error || datasets.error}</p>
      )}

      {jobs.data?.length === 0 && <p>Todavía no hay entrenamientos.</p>}
      {!!jobs.data?.length && (
        <table>
          <thead>
            <tr><th>Datos</th><th>Modelo</th><th>Estado</th><th>Precisión</th><th>F1</th><th>Creado</th><th /></tr>
          </thead>
          <tbody>
            {jobs.data.map((j) => (
              <tr key={j.id}>
                <td>{nameOf(j.dataset_id)}</td>
                <td>{describe(j)}</td>
                <td>
                  <span className={`badge ${j.status}`}>{STATUS[j.status]}</span>
                  {j.error && <div className="error">{j.error}</div>}
                </td>
                <td>{percent(j.metrics?.accuracy)}</td>
                <td>{percent(j.metrics?.f1_macro)}</td>
                <td>{date(j.created_at)}</td>
                <td>{j.status === "done" && <Link to={`/clasificar?modelo=${j.id}`}>Probar</Link>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
