import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";

export function useFetch(path, { interval = 0, silent = false, enabled = true } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const seq = useRef(0);
  const load = useCallback(async () => {
    if (!enabled || !path) return null;
    const my = ++seq.current;
    try {
      const d = await api.get(path, { silent });
      if (my === seq.current) { setData(d); setError(null); }
      return d;
    } catch (e) { if (my === seq.current) setError(e); return null; }
    finally { if (my === seq.current) setLoading(false); }
  }, [path, silent, enabled]);
  useEffect(() => { setLoading(true); load(); }, [load]);
  useEffect(() => {
    if (!enabled || !path) return;
    let t = 0;
    const f = () => { clearTimeout(t); t = setTimeout(() => load(), 250); };
    window.addEventListener("peersive-data", f);
    return () => { window.removeEventListener("peersive-data", f); clearTimeout(t); };
  }, [load, enabled, path]);
  useEffect(() => {
    if (!interval) return;
    const t = setInterval(() => { if (!document.hidden) load(); }, interval);
    return () => clearInterval(t);
  }, [interval, load]);
  return { data, error, loading, reload: load, setData };
}

export function useNow(ms = 30000) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => { const t = setInterval(() => setNow(new Date()), ms); return () => clearInterval(t); }, [ms]);
  return now;
}

export function useDebounced(value, ms = 250) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

export function useLocal(key, initial) {
  const [v, setV] = useState(() => { try { const s = localStorage.getItem(key); return s == null ? initial : JSON.parse(s); } catch { return initial; } });
  const set = useCallback((x) => { setV(x); try { localStorage.setItem(key, JSON.stringify(x)); } catch {  } }, [key]);
  return [v, set];
}
