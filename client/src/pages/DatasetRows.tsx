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
  const [editing, setEditing] = useState<{ row: number; column: string; text: string } | null>(null);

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

  async function saveCell(value: string | null) {
    if (!editing) return;
    const { row, column } = editing;
    setEditing(null);
    setBusy(true);
    try {
      await api.editCell(id, row, column, value);
      dataset.reload();
      await load();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function revertAllEdits() {
    if (!window.confirm("¿Deshacer todas las correcciones y volver a los valores originales?")) return;
    setBusy(true);
    try {
      await api.revertAllEdits(id);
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
      {d && (
        <p>
          Haz clic en una celda para corregirla. El archivo original no cambia: ves el valor corregido
          {" "}({d.edited_count} celdas corregidas){" "}
          {d.edited_count > 0 && <button className="plain" disabled={busy} onClick={revertAllEdits}>Deshacer todas las correcciones</button>}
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
                  {r.values.map((v, i) => {
                    const column = page.columns[i];
                    const original = r.originals[column];
                    if (editing?.row === r.index && editing.column === column) {
                      return (
                        <td key={i}>
                          <input autoFocus aria-label={`Corregir ${column}`} value={editing.text}
                            onChange={(e) => setEditing({ ...editing, text: e.target.value })}
                            onKeyDown={(e) => {
                              if (e.key === "Enter") void saveCell(editing.text);
                              if (e.key === "Escape") setEditing(null);
                            }}
                            onBlur={() => setEditing(null)} />
                        </td>
                      );
                    }
                    return (
                      <td key={i} className={`cell${original !== undefined ? " corrected" : ""}`}>
                        <button className="cellbtn" title="Corregir" disabled={busy}
                          onClick={() => setEditing({ row: r.index, column, text: v })}>{v || " "}</button>
                        {original !== undefined && (
                          <div className="original">
                            Original: {original || "(vacío)"}{" "}
                            <button className="plain" disabled={busy}
                              onMouseDown={(e) => e.preventDefault()}
                              onClick={() => api.editCell(id, r.index, column, null).then(() => { dataset.reload(); return load(); })}>
                              Deshacer
                            </button>
                          </div>
                        )}
                      </td>
                    );
                  })}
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
