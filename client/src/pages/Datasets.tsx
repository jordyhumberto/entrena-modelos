import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Dataset } from "../api";
import { useLoad } from "../hooks";
import { date } from "../util";

export default function Datasets() {
  const { data, error, reload } = useLoad(api.datasets);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!file) return;
    setBusy(true);
    setProblem("");
    try {
      await api.uploadDataset(file, name);
      form.reset();
      setFile(null);
      setName("");
      reload();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(dataset: Dataset) {
    if (!window.confirm(`¿Borrar "${dataset.name}"? No se puede deshacer.`)) return;
    setProblem("");
    try {
      await api.deleteDataset(dataset.id);
      reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <>
      <h1>Datos</h1>
      <p>Sube un CSV con una columna de texto y otra con su etiqueta.</p>
      <form className="card" onSubmit={upload}>
        <label>
          Archivo CSV
          <input type="file" accept=".csv" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <label>
          Nombre (opcional)
          <input value={name} maxLength={200} onChange={(e) => setName(e.target.value)} />
        </label>
        <button disabled={busy || !file}>{busy ? "Subiendo…" : "Subir"}</button>
      </form>
      {(problem || error) && <p className="error" role="alert">{problem || error}</p>}

      {data?.length === 0 && <p>Todavía no hay datos subidos.</p>}
      {!!data?.length && (
        <table>
          <thead>
            <tr><th>Nombre</th><th>Filas</th><th>Excluidas</th><th>Corregidas</th><th>Columnas</th><th>Subido</th><th /></tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.id}>
                <td>{d.name}</td>
                <td>{d.row_count}</td>
                <td>{d.excluded_count || "—"}</td>
                <td>{d.edited_count || "—"}</td>
                <td>{d.columns.map((c) => c.name).join(", ")}</td>
                <td>{date(d.created_at)}</td>
                <td className="actions">
                  <Link to={`/datos/${d.id}`}>Revisar</Link>
                  <Link to={`/entrenamientos?dataset=${d.id}`}>Entrenar</Link>
                  <button className="plain" onClick={() => remove(d)}>Borrar</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
