import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api, type FileSummary } from "../api";
import { useLoad } from "../hooks";
import { loadModels } from "../models";
import { checkFile, date, guessColumns, parseHeader } from "../util";

const NEW_COLUMN = "";

export default function ClassifyFile() {
  const models = useLoad(loadModels, () => 5000);
  const [modelId, setModelId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [header, setHeader] = useState<string[]>([]);
  const [textColumn, setTextColumn] = useState("");
  const [labelColumn, setLabelColumn] = useState(NEW_COLUMN);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [done, setDone] = useState<{ url: string; name: string; summary: FileSummary } | null>(null);

  const model = models.data?.find((m) => m.id === modelId) ?? models.data?.[0];

  async function pick(chosen: File | null) {
    setFile(chosen);
    setDone(null);
    setProblem("");
    setHeader([]);
    if (!chosen) return;
    const invalid = checkFile(chosen.name);
    if (invalid) {
      setProblem(invalid);
      return;
    }
    const columns = parseHeader(await chosen.slice(0, 4096).text());
    const guess = guessColumns(columns);
    setHeader(columns);
    setTextColumn(guess.text);
    setLabelColumn(guess.label);
  }

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!file || !model) return;
    setBusy(true);
    setProblem("");
    setDone(null);
    try {
      const { blob, summary } = await api.classifyFile(model.id, file, textColumn, labelColumn);
      const name = file.name.replace(/\.csv$/i, "") + "-clasificado.csv";
      const url = URL.createObjectURL(blob);
      setDone({ url, name, summary });
      const link = document.createElement("a");
      link.href = url;
      link.download = name;
      link.click();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const summary = done?.summary;
  return (
    <>
      <h1>Clasificar archivo</h1>
      <p>
        Sube un CSV con muchos textos y descarga el mismo archivo con cada texto ya clasificado.
        Usa el mismo formato de los datos de entrenamiento, pero con la columna de etiqueta vacía:{" "}
        <a href="/plantilla-clasificar.csv" download="plantilla-clasificar.csv">descargar plantilla</a>.
      </p>
      {models.data?.length === 0 && <p>Todavía no hay modelos. Crea un <Link to="/entrenamientos">entrenamiento</Link> primero.</p>}
      <form className="card" onSubmit={run}>
        <label>
          Modelo
          <select value={model?.id ?? ""} onChange={(e) => { setModelId(e.target.value); setDone(null); }}>
            {models.data?.map((m) => <option key={m.id} value={m.id}>{m.name} — {date(m.created_at)}</option>)}
          </select>
        </label>
        <label>
          Archivo CSV
          <input type="file" accept=".csv" required onChange={(e) => void pick(e.target.files?.[0] ?? null)} />
        </label>
        {header.length > 0 && (
          <>
            <label>
              Columna con el texto
              <select value={textColumn} onChange={(e) => setTextColumn(e.target.value)}>
                {header.map((h) => <option key={h}>{h}</option>)}
              </select>
            </label>
            <label>
              Dónde escribir la etiqueta
              <select value={labelColumn} onChange={(e) => setLabelColumn(e.target.value)}>
                <option value={NEW_COLUMN}>Crear una columna nueva ("categoria")</option>
                {header.filter((h) => h !== textColumn).map((h) => <option key={h}>{h}</option>)}
              </select>
            </label>
            <p className="hint">
              Si una fila ya trae etiqueta, se respeta y no se cambia. Se añade además la columna
              <code> confianza_%</code>.
            </p>
          </>
        )}
        <button disabled={busy || !file || !model || !header.length}>{busy ? "Clasificando…" : "Clasificar y descargar"}</button>
      </form>
      {(problem || models.error) && <p className="error" role="alert">{problem || models.error}</p>}

      {done && summary && (
        <section className="card" aria-live="polite">
          <h2>Listo</h2>
          <p>
            Se clasificaron <strong>{summary.classified}</strong> textos.
            {summary.kept > 0 && <> {summary.kept} ya traían etiqueta y se respetaron.</>}
            {summary.blank > 0 && <> {summary.blank} filas sin texto quedaron sin etiqueta.</>}
          </p>
          <p>
            La descarga debería haber empezado sola. Si no: <a href={done.url} download={done.name}>descargar {done.name}</a>.
          </p>
          <p className="hint">
            Consejo: en Excel ordena o filtra por <code>confianza_%</code> y revisa a mano las de menos de 60.
          </p>
        </section>
      )}
    </>
  );
}
