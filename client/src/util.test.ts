import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";
import { percent, suggestColumns } from "./util";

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
