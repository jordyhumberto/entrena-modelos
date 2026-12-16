import { useCallback, useEffect, useState } from "react";

/** Carga datos y permite recargarlos. `everyMs` los refresca solos mientras sea un número. */
export function useLoad<T>(load: () => Promise<T>, everyMs?: (data: T) => number | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    let cancelled = false;
    let timer: number | undefined;
    const run = async () => {
      let wait: number | null = null;
      try {
        const result = await load();
        if (cancelled) return;
        setData(result);
        setError("");
        wait = everyMs?.(result) ?? null;
      } catch (e) {
        if (cancelled) return;
        setError((e as Error).message);
        wait = everyMs ? 5000 : null; // si se cae el servidor, se reintenta
      }
      if (wait) timer = window.setTimeout(run, wait);
    };
    run();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // `load` y `everyMs` son funciones fijas en cada pantalla.
  }, [version]); // eslint-disable-line react-hooks/exhaustive-deps

  return { data, error, reload };
}
