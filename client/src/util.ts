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

/** Lee los nombres de columna de la primera línea de un CSV (adivinando el separador). */
export function parseHeader(text: string): string[] {
  const first = text.replace(/^\uFEFF/, "").split(/\r?\n/, 1)[0] ?? "";
  const separators = [",", ";", "\t", "|"];
  const sep = separators.reduce((best, s) => (first.split(s).length > first.split(best).length ? s : best));
  return first.split(sep).map((c) => c.trim().replace(/^"|"$/g, "")).filter(Boolean);
}

/** Propone la columna del texto y la de la etiqueta de un archivo por clasificar. */
export function guessColumns(header: string[]): { text: string; label: string } {
  const find = (names: string[]) => header.find((h) => names.includes(h.toLowerCase()));
  const text = find(["texto", "text", "mensaje"]) ?? header[0] ?? "";
  const label = find(["categoria", "categoría", "etiqueta", "label"]);
  return { text, label: label && label !== text ? label : "" };
}

export const percent = (value: number | null | undefined) =>
  value == null ? "—" : `${Math.round(value * 100)} %`;

export const date = (iso: string) =>
  new Date(iso).toLocaleString("es", { dateStyle: "short", timeStyle: "short" });
