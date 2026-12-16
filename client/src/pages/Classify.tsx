import { type FormEvent, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, type Model, type Prediction } from "../api";
import { useLoad } from "../hooks";
import { date, percent } from "../util";

// El modelo tiene el mismo id que su entrenamiento: así se le pone el nombre de sus datos.
async function loadModels() {
  const [models, jobs, datasets] = await Promise.all([
    api.models(),
    api.jobs().catch(() => []),
    api.datasets().catch(() => []),
  ]);
  return models.map((model: Model) => {
    const datasetId = jobs.find((j) => j.id === model.id)?.dataset_id;
    const name = datasets.find((d) => d.id === datasetId)?.name ?? `Modelo ${model.id.slice(0, 8)}`;
    return { ...model, name };
  });
}

export default function Classify() {
  // Un modelo recién entrenado puede tardar un momento en aparecer.
  const models = useLoad(loadModels, () => 5000);
  const [params] = useSearchParams();
  const [modelId, setModelId] = useState(params.get("modelo") ?? "");
  const [text, setText] = useState("");
  const [result, setResult] = useState<Prediction | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const model = models.data?.find((m) => m.id === modelId) ?? (modelId ? undefined : models.data?.[0]);

  async function classify(event: FormEvent) {
    event.preventDefault();
    if (!model) return;
    setBusy(true);
    setProblem("");
    setResult(null);
    try {
      setResult(await api.predict(model.id, text));
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Clasificar</h1>
      {models.data?.length === 0 && <p>Todavía no hay modelos. Crea un entrenamiento primero.</p>}
      <form className="card" onSubmit={classify}>
        <label>
          Modelo
          <select value={model?.id ?? ""} onChange={(e) => { setModelId(e.target.value); setResult(null); }}>
            {!model && <option value="">Elige un modelo…</option>}
            {models.data?.map((m) => <option key={m.id} value={m.id}>{m.name} — {date(m.created_at)}</option>)}
          </select>
        </label>
        {model && <p className="hint">Etiquetas que conoce: {model.labels.join(", ")}</p>}
        <label>
          Texto
          <textarea rows={4} required maxLength={10000} value={text}
            onChange={(e) => { setText(e.target.value); setResult(null); }} />
        </label>
        <button disabled={busy || !model || !text.trim()}>{busy ? "Clasificando…" : "Clasificar"}</button>
      </form>
      {(problem || models.error) && <p className="error" role="alert">{problem || models.error}</p>}

      {result && (
        <section className="card" aria-live="polite">
          <h2>{result.label} <small>{percent(result.confidence)}</small></h2>
          {result.scores.map((s) => (
            <div className="score" key={s.label}>
              <span>{s.label}</span>
              <meter value={s.score} min={0} max={1} />
              <span>{percent(s.score)}</span>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
