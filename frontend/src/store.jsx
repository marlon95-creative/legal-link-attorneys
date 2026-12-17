import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { api, ApiError } from './lib/api.js';
import { can } from './lib/roles.js';
import { LEAD_STAGES } from './data/constants.js';
import { navigate } from './lib/router.jsx';
import { STAFF_PATH } from './lib/config.js';
import { toast } from './components/ui.jsx';

const Ctx = createContext(null);
export const useStore = () => useContext(Ctx);

/* No sample data anywhere: every list starts empty and is filled from the API after a staff member signs in.
   Which lists are requested depends on the permissions the server returned for this user. */
const EMPTY = {
  users: [], clients: [], matters: [], documents: [], tasks: [], events: [], deadlines: [], messages: [], invoices: [], payments: [], expenses: [], quotes: [], time: [], leads: [], audit: [],
  notices: [], tracker: [], orders: [], proceedings: [], notes: [], lawyers: [], templates: [],
  settings: { reminders: [], requireApprovalBeforeProgress: false, maxFileMB: 5, allowedTypes: [] },
};
const SOURCES = {
  users: ['/users', (u) => can(u, 'team.read')], clients: ['/clients', (u) => can(u, 'clients.read')], matters: ['/matters', (u) => can(u, 'matters.read')],
  leads: ['/leads', (u) => can(u, 'leads.read')], documents: ['/documents', (u) => can(u, 'docs.read')],
  tasks: ['/tasks', (u) => can(u, 'work.rw')], events: ['/events', (u) => can(u, 'work.rw')], deadlines: ['/deadlines', (u) => can(u, 'work.rw')],
  messages: ['/messages', (u) => can(u, 'comms.rw')], invoices: ['/invoices', (u) => can(u, 'billing.read')], payments: ['/payments', (u) => can(u, 'billing.read')],
  quotes: ['/quotes', (u) => can(u, 'billing.read')], expenses: ['/expenses', (u) => can(u, 'billing.read') || can(u, 'work.rw')],
  time: ['/time-entries', (u) => can(u, 'billing.read') || can(u, 'work.rw')], audit: ['/audit?limit=300', (u) => can(u, 'audit.read')], settings: ['/settings', () => true],
  notices: ['/notices', (u) => can(u, 'feed.rw')], tracker: ['/case-tracker', (u) => can(u, 'matters.read')], orders: ['/orders', (u) => can(u, 'matters.read')], proceedings: ['/proceedings', (u) => can(u, 'matters.read')],
  notes: ['/my/notes', (u) => can(u, 'feed.rw')], lawyers: ['/lawyers', (u) => can(u, 'lawyers.manage')], templates: ['/document-templates', (u) => can(u, 'docs.generate')],
};
const ALL = Object.keys(SOURCES);

export function StoreProvider({ children }) {
  const [db, setDb] = useState(EMPTY);
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false); // false until we know whether a staff session exists
  const [loading, setLoading] = useState(false);
  const userRef = useRef(null);
  const reading = useRef(new Set());
  userRef.current = user;

  const refresh = useCallback(async (keys = ALL, u = userRef.current) => {
    if (!u) return;
    const wanted = keys.filter((k) => SOURCES[k] && SOURCES[k][1](u));
    const results = await Promise.all(wanted.map((k) => api.get(SOURCES[k][0]).then((d) => [k, d], (e) => { if (e.status !== 401) toast(`Could not load ${k}: ${e.message}`, true); return [k, null]; })));
    setDb((prev) => { const n = { ...prev }; results.forEach(([k, d]) => { if (d != null) n[k] = d; }); return n; });
  }, []);

  const startSession = useCallback(async (u) => {
    setUser(u);
    if (!u.mustChangePassword) { setLoading(true); await refresh(ALL, u); setLoading(false); }
  }, [refresh]);
  const endSession = useCallback(() => { setUser(null); setDb(EMPTY); }, []);

  useEffect(() => { // restore a session after a page reload: the cookie decides, never browser storage
    let alive = true;
    api.get('/auth/session').then(({ user: u }) => alive && u && startSession(u), () => {}).finally(() => alive && setReady(true));
    return () => { alive = false; };
  }, [startSession]);

  /* Keep every staff member in step with the firm: every ~20 seconds (only while the tab is open) we fetch the firm feed, the case tracker and
     the enquiries. When the feed shows something new that someone else did, the work lists are reloaded too. */
  const lastNotice = useRef(null);
  useEffect(() => {
    if (!user || user.mustChangePassword) return undefined;
    const tick = async () => {
      if (document.hidden) return;
      await refresh(['notices', 'tracker', 'leads', 'users']);
    };
    const id = setInterval(tick, 20000);
    const onVis = () => { if (!document.hidden) tick(); };
    document.addEventListener('visibilitychange', onVis);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', onVis); };
  }, [user, refresh]);
  useEffect(() => {
    const top = db.notices[0]?.id || null;
    if (lastNotice.current && top && top !== lastNotice.current && userRef.current) refresh(['matters', 'tasks', 'events', 'deadlines', 'documents', 'messages', 'orders', 'proceedings', 'clients', 'invoices', 'payments']);
    if (top) lastNotice.current = top;
  }, [db.notices, refresh]);
  useEffect(() => { if (!user) lastNotice.current = null; }, [user]);

  useEffect(() => {
    const ended = () => { if (userRef.current) { endSession(); toast('Your session has ended. Please sign in again.', true); navigate(STAFF_PATH); } };
    const unhandled = (e) => { if (e.reason instanceof ApiError) { e.preventDefault(); if (e.reason.status !== 401) toast(e.reason.message, true); } };
    window.addEventListener('lla-session-ended', ended); window.addEventListener('unhandledrejection', unhandled);
    return () => { window.removeEventListener('lla-session-ended', ended); window.removeEventListener('unhandledrejection', unhandled); };
  }, [endSession]);

  const act = useMemo(() => {
    const mut = async (fn, keys) => { const r = await fn(); if (keys?.length) await refresh(keys); return r; };
    return {
      /* ---- session ---- */
      async login(email, password) { const { user: u } = await api.post('/auth/login', { email, password }); await startSession(u); return u; },
      async logout() { try { await api.post('/auth/logout'); } catch { /* the cookie may already be gone */ } endSession(); },
      async changePassword(currentPassword, newPassword) { await api.post('/auth/change-password', { currentPassword, newPassword }); const { user: u } = await api.get('/auth/me'); await startSession(u); },

      async updateProfile(p) { const { user: u } = await api.patch('/auth/profile', p); setUser(u); await refresh(['users']); return u; },

      /* ---- public service request (no sign-in) ---- */
      async submitEnquiry(kind, p) { const r = await api.post('/public/service-requests', { kind, ...p }); return r.reference; },

      /* ---- leads and clients ---- */
      moveLead(id, dir) {
        const l = userRef.current && db.leads.find((x) => x.id === id); if (!l) return;
        const i = LEAD_STAGES.indexOf(l.stage); const s = LEAD_STAGES[i + (dir === 'back' ? -1 : 1)]; if (!s || s === 'Matter Creation') return;
        return mut(() => api.patch(`/leads/${id}`, { stage: s }), ['leads']);
      },
      claimLead: (id) => mut(() => api.post(`/leads/${id}/claim`), ['leads', 'notices']),
      assignLead: (id, userId) => mut(() => api.patch(`/leads/${id}`, { assignedTo: userId }), ['leads']),
      deleteLead: (id) => mut(() => api.del(`/leads/${id}`), ['leads']),
      deleteClient: (id, cascade) => mut(() => api.del(`/clients/${id}${cascade ? '?cascade=1' : ''}`), ['clients', 'matters', 'documents', 'tasks', 'events', 'deadlines', 'invoices', 'payments', 'tracker']),
      editContact: (cid, i, c) => mut(() => api.patch(`/clients/${cid}/contacts/${i}`, c), ['clients']),
      deleteContact: (cid, i) => mut(() => api.del(`/clients/${cid}/contacts/${i}`), ['clients']),
      async createClient(p) { const c = await api.post('/clients', { ...p }); await refresh(['clients']); return c.id; },
      addContact: (cid, c) => mut(() => api.post(`/clients/${cid}/contacts`, c), ['clients']),
      checkConflicts: (names, clientId) => api.post('/conflicts/check', { names, clientId }).then((r) => r.hits),

      /* ---- matters ---- */
      async openMatter(p) { const r = await api.post('/matters', p); await refresh(['matters', 'tasks', 'deadlines', 'leads']); return r; },
      approveMatter: (id) => mut(() => api.post(`/matters/${id}/approve`), ['matters', 'tasks', 'deadlines']),
      setMatter: (id, patch) => mut(() => api.patch(`/matters/${id}`, patch), ['matters', 'tracker']),
      saveMortgage: (id, data) => mut(() => api.put(`/matters/${id}/mortgage`, data), ['matters']),
      grantAccess: (id, userId, on) => mut(() => api.post(`/matters/${id}/grants`, { userId, on }), ['matters']),
      addNote: (id, text) => mut(() => api.post(`/matters/${id}/notes`, { text }), ['matters']),
      deleteNote: (id, i) => mut(() => api.del(`/matters/${id}/notes/${i}`), ['matters']),
      deleteMatter: (id, cascade) => mut(() => api.del(`/matters/${id}`), ['matters', 'documents', 'tasks', 'events', 'deadlines', 'messages', 'invoices', 'payments', 'tracker', 'orders', 'proceedings']),
      addOrder: (p) => mut(() => api.post('/orders', p), ['orders', 'tracker', 'notices']),
      setOrder: (id, p) => mut(() => api.patch(`/orders/${id}`, p), ['orders', 'tracker']),
      deleteOrder: (id) => mut(() => api.del(`/orders/${id}`), ['orders', 'tracker']),
      addProceeding: (p) => mut(() => api.post('/proceedings', p), ['proceedings', 'tracker', 'notices']),
      setProceeding: (id, p) => mut(() => api.patch(`/proceedings/${id}`, p), ['proceedings', 'tracker']),
      deleteProceeding: (id) => mut(() => api.del(`/proceedings/${id}`), ['proceedings', 'tracker']),

      /* ---- documents ---- */
      uploadDoc(p) {
        const f = new FormData(); f.append('file', p.file);
        if (p.replaceId) return mut(() => api.upload(`/documents/${p.replaceId}/versions`, f), ['documents']);
        if (p.matterId) f.append('matterId', p.matterId); if (p.clientId) f.append('clientId', p.clientId); if (p.person) f.append('person', p.person);
        f.append('folder', p.folder); if (p.name) f.append('name', p.name);
        return mut(() => api.upload('/documents', f), ['documents']);
      },
      advanceDoc: (id, dir) => mut(() => api.post(`/documents/${id}/advance`, { direction: dir === 'back' ? 'back' : 'forward' }), ['documents']),
      deleteDoc: (id) => mut(() => api.del(`/documents/${id}`), ['documents', 'tracker']),
      async generateDoc(p) { const d = await api.post('/documents/generate', p); await refresh(['documents', 'tracker']); return d; },

      /* ---- work ---- */
      addTask: (p) => mut(() => api.post('/tasks', p), ['tasks']),
      deleteTask: (id) => mut(() => api.del(`/tasks/${id}`), ['tasks']),
      deleteEvent: (id) => mut(() => api.del(`/events/${id}`), ['events', 'tracker']),
      deleteDeadline: (id) => mut(() => api.del(`/deadlines/${id}`), ['deadlines']),
      deleteMessage: (id) => mut(() => api.del(`/messages/${id}`), ['messages']),
      setTask: (id, patch) => mut(() => api.patch(`/tasks/${id}`, patch), ['tasks']),
      taskNote: (id, kind, text) => mut(() => api.post(`/tasks/${id}/${kind === 'sub' ? 'subtasks' : 'comments'}`, { text }), ['tasks']),
      toggleSub: (id, i) => mut(() => api.patch(`/tasks/${id}/subtasks/${i}`), ['tasks']),
      addEvent: (p) => mut(() => api.post('/events', p), ['events', 'tracker', 'notices']),
      setEvent: (id, patch) => mut(() => api.patch(`/events/${id}`, patch), ['events']),
      addDeadline: (p) => mut(() => api.post('/deadlines', p), ['deadlines']),
      setDeadline: (id, patch) => mut(() => api.patch(`/deadlines/${id}`, patch), ['deadlines']),
      postMessage: (matterId, body, internal) => mut(() => api.post('/messages', { matterId, body, internal: !!internal }), ['messages']),
      async markRead(matterId) {
        const u = userRef.current; if (!u || reading.current.has(matterId)) return;
        if (!db.messages.some((g) => g.matterId === matterId && !g.readBy.includes(u.id))) return;
        reading.current.add(matterId);
        try { await mut(() => api.post(`/matters/${matterId}/messages/read`), ['messages']); } finally { reading.current.delete(matterId); }
      },

      /* ---- billing ---- */
      async createInvoice(p) { const i = await api.post('/invoices', p); await refresh(['invoices']); return i.no; },
      async recordPayment(inv, p) { const r = await api.post(`/invoices/${inv.id}/payments`, { amount: p.amount, method: p.method, date: p.date || undefined }); await refresh(['payments', 'invoices']); return r.receiptNo; },
      addExpense: (p) => mut(() => api.post('/expenses', p), ['expenses']),
      deleteInvoice: (id, cascade) => mut(() => api.del(`/invoices/${id}${cascade ? '?cascade=1' : ''}`), ['invoices', 'payments', 'tracker']),
      deletePayment: (id) => mut(() => api.del(`/payments/${id}`), ['payments', 'tracker']),
      deleteExpense: (id) => mut(() => api.del(`/expenses/${id}`), ['expenses']),
      deleteQuote: (id) => mut(() => api.del(`/quotes/${id}`), ['quotes']),
      deleteTime: (id) => mut(() => api.del(`/time-entries/${id}`), ['time']),
      addQuote: (p) => mut(() => api.post('/quotes', p), ['quotes']),
      addTime: (p) => mut(() => api.post('/time-entries', p), ['time']),

      /* ---- staff accounts (Super Admin only; the server enforces this) ---- */
      createStaff: (p) => mut(() => api.post('/users', p), ['users']),
      updateStaff: (id, patch) => mut(() => api.patch(`/users/${id}`, patch), ['users']),
      deleteStaff: (id) => mut(() => api.del(`/users/${id}`), ['users', 'lawyers']),
      resetStaffPassword: (id, newPassword) => api.post(`/users/${id}/reset-password`, { newPassword }),
      saveSettings: (p) => mut(() => api.put('/settings', p), ['settings']),
      refreshAudit: () => refresh(['audit']),

      /* ---- firm feed and private notes ---- */
      postNotice: (p) => mut(() => api.post('/notices', p), ['notices']),
      markNoticesRead: (ids) => mut(() => api.post('/notices/read', ids ? { ids } : { all: true }), ['notices']),
      deleteNotice: (id) => mut(() => api.del(`/notices/${id}`), ['notices']),
      addNoteMine: (p) => mut(() => api.post('/my/notes', p), ['notes']),
      saveNoteMine: (id, p) => mut(() => api.patch(`/my/notes/${id}`, p), ['notes']),
      deleteNoteMine: (id) => mut(() => api.del(`/my/notes/${id}`), ['notes']),

      /* ---- lawyers and advocates (Super Admin) ---- */
      addLawyer: (p) => mut(() => api.post('/lawyers', p), ['lawyers']),
      setLawyer: (id, p) => mut(() => api.patch(`/lawyers/${id}`, p), ['lawyers']),
      deleteLawyer: (id) => mut(() => api.del(`/lawyers/${id}`), ['lawyers']),
      uploadLawyerPhoto(id, file) { const f = new FormData(); f.append('photo', file); return mut(() => api.upload(`/lawyers/${id}/photo`, f), ['lawyers']); },
      deleteLawyerPhoto: (id) => mut(() => api.del(`/lawyers/${id}/photo`), ['lawyers']),
    };
  }, [db.leads, db.messages, refresh, startSession, endSession]);

  return <Ctx.Provider value={{ db, user, act, ready, loading, refresh }}>{children}</Ctx.Provider>;
}
