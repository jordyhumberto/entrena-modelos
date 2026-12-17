import { api, type Model } from "./api";

// El modelo tiene el mismo id que su entrenamiento: así se le pone el nombre de sus datos.
export async function loadModels() {
  const [models, jobs, datasets] = await Promise.all([
    api.models(),
    api.jobs().catch(() => []),
    api.datasets().catch(() => []),
  ]);
  return models.map((model: Model) => {
    const datasetId = jobs.find((j) => j.id === model.id)?.dataset_id;
    const name = datasets.find((d) => d.id === datasetId)?.name ?? `Modelo ${model.id.slice(0, 8)}`;
    return { ...model, name };
  });
}
