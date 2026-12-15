import { request, requestBlob } from "./api.js";


export const getHealth = () => request("/health");

export const listResults = () => request("/results");

export async function analyzeFiles(files, method = "rules") {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  const { records } = await request(`/analyze?method=${method}`, { method: "POST", body: form, isForm: true });
  return records;
}

export const deleteResult = (id) => request(`/results/${id}`, { method: "DELETE" });

export const clearResults = () => request("/results", { method: "DELETE" });

export async function downloadResultFile(id, filename) {
  const blob = await requestBlob(`/results/${id}/file`);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export const getCriteria = async () => (await request("/criteria")).kriteria;

export const rankCandidates = (kriteria, simpan = false) =>
  request("/rank", { method: "POST", body: { kriteria, simpan } });
