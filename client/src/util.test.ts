import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";
import { checkFile, guessColumns, parseHeader, percent, suggestColumns } from "./util";

const column = (name: string, unique_count: number, is_label_candidate = false) =>
  ({ name, unique_count, is_label_candidate });

describe("suggestColumns", () => {
  it("usa como etiqueta la candidata y como texto la de más valores distintos", () => {
    const columns = [column("categoria", 3, true), column("id_lote", 10), column("texto", 70)];
    expect(suggestColumns(columns)).toEqual({ text: "texto", label: "categoria" });
  });

  it("sin candidata usa la segunda columna", () => {
    expect(suggestColumns([column("a", 9), column("b", 8)])).toEqual({ text: "a", label: "b" });
  });
});

describe("checkFile", () => {
  it("avisa cuando es un Excel o no es CSV", () => {
    expect(checkFile("datos.CSV")).toBeNull();
    expect(checkFile("datos.xlsx")).toContain("Excel");
    expect(checkFile("datos.XLS")).toContain("Excel");
    expect(checkFile("datos.txt")).toContain(".csv");
  });
});

describe("archivo por clasificar", () => {
  it("lee el encabezado con cualquier separador y con BOM", () => {
    expect(parseHeader("\uFEFFtexto,categoria\r\nhola,")).toEqual(["texto", "categoria"]);
    expect(parseHeader('id;"texto";categoría\n1;a;')).toEqual(["id", "texto", "categoría"]);
  });

  it("adivina las columnas", () => {
    expect(guessColumns(["id", "Texto", "Categoria"])).toEqual({ text: "Texto", label: "Categoria" });
    expect(guessColumns(["mensaje", "otro"])).toEqual({ text: "mensaje", label: "" });
    expect(guessColumns(["a", "b"])).toEqual({ text: "a", label: "" });
  });
});

describe("mensajes", () => {
  it("lee errores de texto y de validación", () => {
    expect(errorMessage({ detail: "Dataset no encontrado" }, 404)).toBe("Dataset no encontrado");
    expect(errorMessage({ detail: [{ msg: "Falta" }, { msg: "Mal" }] }, 422)).toBe("Falta. Mal");
    expect(errorMessage(null, 502)).toBe("Error 502");
  });

  it("muestra porcentajes o una raya", () => {
    expect(percent(0.734)).toBe("73 %");
    expect(percent(null)).toBe("—");
  });
});
