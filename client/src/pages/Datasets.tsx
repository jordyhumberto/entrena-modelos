import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Dataset } from "../api";
import { useLoad } from "../hooks";
import { checkFile, date } from "../util";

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
    const invalid = checkFile(file.name);
    if (invalid) {
      setProblem(invalid);
      return;
    }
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
      <p>Sube un archivo CSV con ejemplos de texto y su etiqueta. Con eso se entrena un modelo que aprende a clasificar textos nuevos.</p>
      <details className="card help" open={!data?.length}>
        <summary>Cómo preparar tu archivo</summary>
        <p className="hint">¿Primera vez? Mira la <Link to="/guia">guía paso a paso</Link>.</p>
        <p>
          <a href="/plantilla-datos.csv" download="plantilla-datos.csv">Descargar plantilla (CSV)</a>: ábrela con
          Excel, borra los ejemplos y escribe los tuyos.
        </p>
        <ol>
          <li>La <strong>primera fila</strong> son los nombres de las columnas. Déjalos como están o cámbialos, pero no los repitas.</li>
          <li>Columna <strong>texto</strong>: lo que quieres clasificar (un mensaje, una frase, un comentario).</li>
          <li>Columna <strong>categoria</strong>: la etiqueta correcta de ese texto, escrita <em>siempre igual</em> ("saludo", no "Saludo" a veces y "saludos" otras).</li>
          <li>Una fila por ejemplo, sin filas ni columnas vacías en medio.</li>
          <li>Pon <strong>al menos 2 etiquetas distintas</strong>, y conviene tener unos <strong>10 ejemplos o más por etiqueta</strong>. Con más ejemplos, mejores resultados.</li>
          <li>Guarda como <strong>CSV UTF-8</strong>: en Excel, Archivo → Guardar como → "CSV UTF-8 (delimitado por comas)". Así no se pierden las tildes ni las eñes.</li>
          <li>Tamaño máximo: 50 MB.</li>
        </ol>
        <p className="hint">Después de subirlo puedes revisar las filas, excluir las que no quieras o corregir celdas antes de entrenar.</p>
      </details>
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
