// Thin API client. In-memory only — no localStorage/sessionStorage.
const headers = { "Content-Type": "application/json" };

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers, body: JSON.stringify(body || {}) });
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}
async function get(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}

export const api = {
  caseInfo: () => get("/api/case"),
  start: () => post("/api/sessions", {}),
  turn: (id, text) => post(`/api/sessions/${id}/turn`, { text }),
  end: (id) => post(`/api/sessions/${id}/end`, {}),
  retry: (id) => post(`/api/sessions/${id}/retry`, {}),
  speech: (text) => post("/api/speech", { text }),
};
