import { MORTGAGE_FOLDERS, MORTGAGE_TYPE } from '../data/constants.js';
import { can, canSeeMatter } from './roles.js';
import { daysFromToday, todayISO } from './utils.js';
import { invBalance } from './finance.js';

export function dashboard(db, u) {
  const vis = db.matters.filter((m) => canSeeMatter(u, m)); const ids = new Set(vis.map((m) => m.id)); const t = todayISO(); const mine = (x) => ids.has(x.matterId);
  const work = can(u, 'work.rw'); const events = work ? db.events.filter(mine) : []; const tasks = work ? db.tasks.filter(mine) : []; const dls = work ? db.deadlines.filter(mine) : [];
  const docs = can(u, 'docs.read') ? db.documents.filter(mine) : []; const inv = can(u, 'billing.read') ? db.invoices.filter(mine).filter((i) => i.status !== 'Cancelled') : [];
  const missing = []; if (can(u, 'docs.read')) vis.filter((m) => m.type === MORTGAGE_TYPE && m.status !== 'Closed').forEach((m) => MORTGAGE_FOLDERS.filter((f) => f.req).forEach((f) => { if (!db.documents.some((d) => d.matterId === m.id && d.folder === f.key)) missing.push({ m, f: f.key }); }));
  return {
    hearingsToday: events.filter((e) => e.date === t && e.kind !== 'Appointment'),
    deadlines48: dls.filter((d) => d.status === 'Open' && d.due >= t && daysFromToday(d.due) <= 2), overdueDeadlines: dls.filter((d) => d.status === 'Open' && d.due < t),
    overdueTasks: tasks.filter((x) => x.status !== 'Done' && x.due && x.due < t),
    docsReview: docs.filter((d) => d.status === 'In Review'),
    newEnquiries: can(u, 'leads.read') ? db.leads.filter((l) => l.stage === 'Enquiry') : [],
    outstanding: inv.reduce((s, i) => s + invBalance(db, i), 0), billing: can(u, 'billing.read'),
    upcoming: events.filter((e) => e.date >= t).sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time)).slice(0, 6),
    active: vis.filter((m) => m.status !== 'Closed'), newMatters: vis.filter((m) => daysFromToday(m.createdAt) >= -14 && m.status !== 'Closed'),
    pendingApproval: vis.filter((m) => m.approval.state === 'Pending'),
    unread: can(u, 'comms.rw') ? db.messages.filter((g) => ids.has(g.matterId) && !g.readBy.includes(u.id)) : [], missing,
    workload: db.users.filter((x) => x.active !== false).map((x) => ({ u: x, open: tasks.filter((k) => k.assignee === x.id && k.status !== 'Done').length, matters: vis.filter((m) => m.team.includes(x.id) && m.status !== 'Closed').length })),
  };
}
