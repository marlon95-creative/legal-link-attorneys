export const pad = (n) => String(n).padStart(2, '0');
export const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const todayISO = () => isoDate(new Date());
export const addDays = (n, base) => { const d = base ? new Date(base) : new Date(); d.setDate(d.getDate() + n); return isoDate(d); };
export const nowISO = () => new Date().toISOString();
export const uid = (p) => p + Math.random().toString(36).slice(2, 9);
export const fmtDate = (s) => { if (!s) return '—'; const d = new Date(s.length === 10 ? s + 'T00:00:00' : s); return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }); };
export const fmtDateTime = (s) => { if (!s) return '—'; const d = new Date(s); return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' }) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()); };
export const daysFromToday = (s) => Math.round((new Date(s.slice(0, 10) + 'T00:00:00') - new Date(todayISO() + 'T00:00:00')) / 86400000);
export const money = (n, cur = 'TZS') => `${cur} ${Math.round(Number(n) || 0).toLocaleString('en-US')}`;
export const num = (n) => Math.round(Number(n) || 0).toLocaleString('en-US');
export const initials = (n) => String(n).split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
export const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
export const fmtSize = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB');
/* Safe browser storage (theme preference only; never sessions or personal data) */
const mem = {};
export const store = {
  get(k) { try { const v = localStorage.getItem(k); return v === null ? mem[k] ?? null : v; } catch { return mem[k] ?? null; } },
  set(k, v) { mem[k] = v; try { localStorage.setItem(k, v); } catch { /* ignore */ } },
  del(k) { delete mem[k]; try { localStorage.removeItem(k); } catch { /* ignore */ } },
};
