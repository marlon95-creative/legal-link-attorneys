import { API_BASE } from './config.js';

/* Single door to the backend. The session lives in an HttpOnly cookie that scripts cannot read, so this module
   never sees or stores a token. Every request carries X-Requested-With, which the server requires on writes. */
export class ApiError extends Error {
  constructor(status, code, message, fields) { super(message || 'Request failed'); this.status = status; this.code = code; this.fields = fields || null; }
}
const HEADERS = { 'X-Requested-With': 'LLA-WEB' };

async function request(method, path, { json, form, signal } = {}) {
  const headers = { ...HEADERS, Accept: 'application/json' };
  let body;
  if (json !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(json); } else if (form) body = form;
  let res;
  try { res = await fetch(API_BASE + path, { method, headers, body, credentials: 'include', cache: 'no-store', signal }); }
  catch { throw new ApiError(0, 'NETWORK', 'Cannot reach the server. Check your connection and try again.'); }
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON error page */ }
  if (!res.ok) {
    const err = new ApiError(res.status, data?.error, data?.message || 'Something went wrong. Please try again.', data?.fields);
    if (res.status === 401 && !path.startsWith('/auth/login')) window.dispatchEvent(new CustomEvent('lla-session-ended'));
    throw err;
  }
  return data;
}
export const api = {
  get: (p, o) => request('GET', p, o), post: (p, json, o) => request('POST', p, { json, ...o }), put: (p, json) => request('PUT', p, { json }),
  patch: (p, json) => request('PATCH', p, { json }), del: (p) => request('DELETE', p),
  upload: (p, form) => request('POST', p, { form }),
};
export const documentUrl = (docId, v) => `${API_BASE}/documents/${encodeURIComponent(docId)}/versions/${encodeURIComponent(v)}/file`;
