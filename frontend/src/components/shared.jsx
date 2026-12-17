import { Link } from '../lib/router.jsx';
import { Pill } from './ui.jsx';
import { daysFromToday, fmtDate } from '../lib/utils.js';
import { canSeeMatter } from '../lib/roles.js';

export const userName = (db, id) => db.users.find((u) => u.id === id)?.name || '—';
export const clientName = (db, id) => db.clients.find((c) => c.id === id)?.name || '—';
export const matterOf = (db, id) => db.matters.find((m) => m.id === id);
export const visibleMatters = (db, u) => db.matters.filter((m) => canSeeMatter(u, m));
export const staffOptions = (db) => db.users.filter((x) => x.active !== false).map((x) => [x.id, x.name]);
export const prioPill = (p) => <Pill kind={p === 'Urgent' ? 'bad' : p === 'High' ? 'warn' : ''}>{p}</Pill>;
export const statusPill = (s) => <Pill kind={s === 'Closed' ? '' : s === 'Conflict Check' ? 'warn' : ['Hearing', 'Judgment', 'Appeal'].includes(s) ? 'info' : 'ok'}>{s}</Pill>;
export const stateBadge = (s) => <Pill kind={s === 'Paid' ? 'ok' : s === 'Overdue' ? 'bad' : s === 'Part-paid' ? 'warn' : 'info'}>{s}</Pill>;
export function dlPill(x) {
  if (x.status === 'Done') return <Pill kind="ok">Done</Pill>; const n = daysFromToday(x.due);
  return n < 0 ? <Pill kind="bad">Overdue {-n}d · {fmtDate(x.due)}</Pill> : n <= 2 ? <Pill kind="warn">Due {n === 0 ? 'today' : `in ${n}d`} · {fmtDate(x.due)}</Pill> : <Pill kind="info">{fmtDate(x.due)}</Pill>;
}
export const MatterLink = ({ m, tab, base = '/portal/matters' }) => m ? <><Link to={`${base}/${m.id}${tab ? '?tab=' + tab : ''}`}>{m.title}</Link><div className="muted small mono">{m.ref || 'Awaiting approval'}</div></> : '—';
