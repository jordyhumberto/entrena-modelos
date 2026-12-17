import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type RowsPage, type RowView } from "../api";
import { useLoad } from "../hooks";

const PAGE = 50;

export default function DatasetRows() {
  const { id = "" } = useParams();
  const dataset = useLoad(() => api.dataset(id));
  const [view, setView] = useState<RowView>("all");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<RowsPage | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setPage(await api.datasetRows(id, { offset, limit: PAGE, q, view }));
      setProblem("");
    } catch (e) {
      setProblem((e as Error).message);
    }
  }, [id, offset, q, view]);

  useEffect(() => { void load(); }, [load]);

  const rows = page?.rows ?? [];
  const allSelected = rows.length > 0 && rows.every((r) => selected.has(r.index));

  function toggle(index: number) {
    const next = new Set(selected);
    if (!next.delete(index)) next.add(index);
    setSelected(next);
  }

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(rows.map((r) => r.index)));
  }

  async function change(excluded: boolean) {
    setBusy(true);
    try {
      await api.setExcluded(id, [...selected], excluded);
      setSelected(new Set());
      dataset.reload();
      await load();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function restoreAll() {
    if (!window.confirm("¿Volver a incluir todas las filas excluidas?")) return;
    setBusy(true);
    try {
      await api.restoreAll(id);
      setSelected(new Set());
      dataset.reload();
      await load();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const d = dataset.data;
  const total = page?.total ?? 0;
  const last = Math.min(offset + PAGE, total);

  return (
    <>
      <p><Link to="/datos">← Datos</Link></p>
      <h1>{d?.name ?? "Dataset"}</h1>
      {d && (
        <p>
          {d.row_count} filas, {d.excluded_count} excluidas: se entrenará con{" "}
          <strong>{d.row_count - d.excluded_count}</strong>. Excluir no borra nada y se puede deshacer.{" "}
          {d.excluded_count > 0 && <button className="plain" disabled={busy} onClick={restoreAll}>Volver a incluir todas</button>}
        </p>
      )}

      <div className="toolbar">
        <select aria-label="Mostrar" value={view} onChange={(e) => { setView(e.target.value as RowView); setOffset(0); setSelected(new Set()); }}>
          <option value="all">Todas</option>
          <option value="included">Incluidas</option>
          <option value="excluded">Excluidas</option>
        </select>
        <form onSubmit={(e) => { e.preventDefault(); setQ(search); setOffset(0); setSelected(new Set()); }}>
          <input placeholder="Buscar en las filas…" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button>Buscar</button>
        </form>
        <span className="spacer" />
        <button disabled={busy || selected.size === 0} onClick={() => change(true)}>Excluir ({selected.size})</button>
        <button disabled={busy || selected.size === 0} onClick={() => change(false)}>Incluir ({selected.size})</button>
      </div>
      {(problem || dataset.error) && <p className="error" role="alert">{problem || dataset.error}</p>}

      {page && total === 0 && <p>No hay filas con este filtro.</p>}
      {page && total > 0 && (
        <>
          <table>
            <thead>
              <tr>
                <th><input type="checkbox" aria-label="Elegir las de esta página" checked={allSelected} onChange={toggleAll} /></th>
                <th>#</th>
                {page.columns.map((c) => <th key={c}>{c}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.index} className={r.excluded ? "excluded" : ""}>
                  <td><input type="checkbox" aria-label={`Fila ${r.index + 1}`} checked={selected.has(r.index)} onChange={() => toggle(r.index)} /></td>
                  <td>{r.index + 1}{r.excluded && <span className="badge failed">excluida</span>}</td>
                  {r.values.map((v, i) => <td key={i} className="cell">{v}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="pager">
            <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Anterior</button>
            {offset + 1}–{last} de {total}
            <button disabled={last >= total} onClick={() => setOffset(offset + PAGE)}>Siguiente</button>
          </p>
        </>
      )}
    </>
  );
}
