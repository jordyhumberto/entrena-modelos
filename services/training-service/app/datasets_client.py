"""Pregunta a datasets-service por un dataset (nunca leemos su base de datos)."""
import httpx


class DatasetsUnavailable(Exception):
    pass


class DatasetsClient:
    def __init__(self, base_url: str):
        self._base = base_url

    def get(self, dataset_id: str) -> dict | None:
        try:
            r = httpx.get(f"{self._base}/datasets/{dataset_id}", timeout=10)
            if r.status_code == 404:
                return None
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise DatasetsUnavailable(str(e)) from e
        return r.json()
