let onError = (m) => console.error(m);
export const setErrorHandler = (fn) => { onError = fn; };

async function call(method, path, body, { silent = false } = {}) {
  const opt = { method, headers: {} };
  if (body !== undefined) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  let res;
  try { res = await fetch("/api" + path, opt); }
  catch (e) { if (!silent) onError("Can't reach Peersive. Is it still running?"); throw e; }
  let data = null;
  try { data = await res.json(); } catch {  }
  if (res.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event("peersive-locked"));
  if (!res.ok) {
    const msg = (data && data.error) || `Request failed (${res.status})`;
    if (!silent) onError(msg);
    const err = new Error(msg); err.status = res.status; throw err;
  }
  if (method !== "GET" && !path.startsWith("/auth/")) notifyDataChanged();
  return data;
}

export function notifyDataChanged() { window.dispatchEvent(new Event("peersive-data")); }

export const api = {
  get: (p, o) => call("GET", p, undefined, o),
  post: (p, b = {}, o) => call("POST", p, b, o),
  put: (p, b = {}, o) => call("PUT", p, b, o),
  patch: (p, b = {}, o) => call("PATCH", p, b, o),
  del: (p, o) => call("DELETE", p, undefined, o),
  upload: async (p, formData) => {
    const res = await fetch("/api" + p, { method: "POST", body: formData });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) { onError(data.error || "Upload failed"); throw new Error(data.error); }
    return data;
  },
};
