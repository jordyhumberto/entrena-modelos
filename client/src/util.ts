import type { Column } from "./api";

/** Propone qué columna es la etiqueta (pocos valores distintos) y cuál el texto (muchos). */
export function suggestColumns(columns: Column[]): { text: string; label: string } {
  const label = columns.find((c) => c.is_label_candidate)?.name ?? columns[1]?.name ?? "";
  const rest = columns.filter((c) => c.name !== label);
  const text = [...rest].sort((a, b) => b.unique_count - a.unique_count)[0]?.name ?? "";
  return { text, label };
}

/** Revisa el archivo antes de subirlo. Devuelve un mensaje si hay un problema evidente. */
export function checkFile(name: string): string | null {
  const lower = name.toLowerCase();
  if (/\.xlsx?$/.test(lower)) {
    return "Eso es un Excel. Ábrelo y usa Archivo → Guardar como → CSV UTF-8 (delimitado por comas), y sube ese archivo.";
  }
  if (!lower.endsWith(".csv")) return "El archivo debe terminar en .csv";
  return null;
}

export const percent = (value: number | null | undefined) =>
  value == null ? "—" : `${Math.round(value * 100)} %`;

export const date = (iso: string) =>
  new Date(iso).toLocaleString("es", { dateStyle: "short", timeStyle: "short" });
