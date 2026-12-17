import { useEffect, useState } from 'react';
import { Field, Form, Kpi, Modal, Note, PageHead, Panel, Pill, Search, Table, attempt, toast } from '../components/ui.jsx';
import { Link } from '../lib/router.jsx';
import { PasswordPair } from '../components/password.jsx';
import { clientName, matterOf, userName } from '../components/shared.jsx';
import { useStore } from '../store.jsx';
import { can, canSeeMatter, isAdmin } from '../lib/roles.js';
import { DeleteBtn } from '../components/confirm.jsx';
import { dashboard } from '../lib/dashboard.js';
import { invBalance, invPaid, invState, invTotal } from '../lib/finance.js';
import { fmtDateTime, norm, num } from '../lib/utils.js';
import { STAFF_ROLE_LABELS } from '../data/constants.js';

export function Team() {
  const { user, refresh } = useStore();
  useEffect(() => { refresh(['users']); }, []); // eslint-disable-line
  return isAdmin(user) ? <StaffManagement /> : <StaffDirectory />;
}

/* What staff see: a plain directory. No roles, no permissions, no accounts' status. */
function StaffDirectory() {
  const { db, user } = useStore(); const d = dashboard(db, user);
  return (
    <>
      <PageHead title="Staff directory" sub="Who is who at the firm, and what each person is working on." />
      <Table heads={['Name', 'Email', 'Phone', { t: 'Open tasks', num: true }, { t: 'Active matters', num: true }]} empty="No colleagues yet.">{db.users.filter((x) => x.active !== false).map((x) => { const w = d.workload.find((k) => k.u.id === x.id); return (
        <tr key={x.id}><td><strong>{x.name}</strong>{x.title && <div className="muted small">{x.title}</div>}</td><td className="small">{x.email}</td><td className="small">{x.phone || '—'}</td><td className="num">{w ? w.open : '—'}</td><td className="num">{w ? w.matters : '—'}</td></tr>); })}</Table>
    </>
  );
}

/* Super Admin only. This is the one place roles are visible or changeable. */
function StaffManagement() {
  const { db, user, act, refresh } = useStore(); const d = dashboard(db, user); const [reset, setReset] = useState(null); const [edit, setEdit] = useState(null);
  const rows = [['View clients, cases and the case tracker', 1], ['Open cases, add parties, judges, court orders, proceedings and the decision', 1], ['Upload, generate and remove client documents', 1], ['Tasks, calendar, deadlines, communications, billing entries', 1], ['Firm feed and private notes', 1], ['Take an enquiry and work on it', 1], ['Change own job title, phone and password', 1],
    ['Create staff, reset passwords, change roles', 0], ['Assign enquiries, approve conflict reviews', 0], ['Manage lawyers and advocates on the public page', 0], ['Reports, settings, audit log', 0], ['Delete anything', 0]];
  return (
    <>
      <PageHead title="Staff management" sub="Only you can see roles. Staff cannot see their own role, anyone else's, or any permission.">
        <Link className="btn" to="/portal/team/new">Create staff account</Link></PageHead>
      <Table heads={['Name', 'Email', 'Role', 'Status', { t: 'Open tasks', num: true }, { t: 'Active matters', num: true }, '']}>{db.users.map((x) => { const w = d.workload.find((k) => k.u.id === x.id); const me = x.id === user.id; return (
        <tr key={x.id}><td><strong>{x.name}</strong>{x.title && <div className="muted small">{x.title}</div>}</td><td className="small">{x.email}{x.phone && <><br />{x.phone}</>}</td>
          <td>{me ? STAFF_ROLE_LABELS[x.role] : <select value={x.role} onChange={(e) => attempt(async () => { await act.updateStaff(x.id, { role: e.target.value }); toast('Role updated and recorded in the audit log.'); })} aria-label={`Role for ${x.name}`}>{Object.entries(STAFF_ROLE_LABELS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>}</td>
          <td>{x.active === false ? <Pill kind="bad">Deactivated</Pill> : x.mustChangePassword ? <Pill kind="warn">Must set new password</Pill> : <Pill kind="ok">Active</Pill>}</td>
          <td className="num">{w ? w.open : '—'}</td><td className="num">{w ? w.matters : '—'}</td>
          <td style={{ whiteSpace: 'nowrap' }}><button className="btn ghost sm" onClick={() => setEdit(x)}>Edit</button> {!me && <><button className="btn ghost sm" onClick={() => setReset(x)}>Reset password</button> <button className="btn ghost sm" onClick={() => attempt(async () => { await act.updateStaff(x.id, { active: x.active === false }); toast(x.active === false ? 'Account reactivated.' : 'Account deactivated. The person is signed out.'); })}>{x.active === false ? 'Reactivate' : 'Deactivate'}</button> <DeleteBtn what={`${x.name}'s account`} onDelete={() => act.deleteStaff(x.id)} /></>}</td></tr>); })}</Table>
      <Panel title="What each role can do (visible only to you)"><div className="tbl-wrap"><table><thead><tr><th>Area</th><th>Staff</th><th>Super Admin</th></tr></thead><tbody>{rows.map(([l, staff]) => <tr key={l}><td>{l}</td><td>{staff ? <Pill kind="ok">Yes</Pill> : <span className="muted">No</span>}</td><td><Pill kind="ok">Yes</Pill></td></tr>)}</tbody></table></div>
        <p className="muted small">All staff have identical access; job titles are free text and change nothing. Staff open the full workspace of a case when they are on its team or have been granted access; everyone sees the read-only case tracker. The server enforces all of this.</p></Panel>
      {reset && <Modal title={`Reset password: ${reset.name}`} onClose={() => setReset(null)}>
        <p className="muted">Set a temporary password and give it to {reset.name} in person or by phone. They will be signed out everywhere and must choose their own password at the next sign-in.</p>
        <Form onSubmit={async (f) => { if (f.newPassword !== f.confirm) throw Object.assign(new Error('v'), { fields: { confirm: 'The two passwords do not match.' } }); await act.resetStaffPassword(reset.id, f.newPassword); await refresh(['users']); setReset(null); toast('Password reset. They must choose a new one at next sign-in.'); }}>
          <PasswordPair prefix="rs" label="Temporary password" />
          <button className="btn" type="submit">Reset password</button></Form></Modal>}
      {edit && <Modal title={`Edit ${edit.name}`} onClose={() => setEdit(null)}>
        <Form onSubmit={async (f) => { await act.updateStaff(edit.id, { name: f.name, title: f.title, phone: f.phone }); setEdit(null); toast('Saved.'); }}>
          <Field label="Full name" name="name" id="ed-name" defaultValue={edit.name} required /><Field label="Job title" name="title" id="ed-title" defaultValue={edit.title} hint="Free text. A title never changes what someone can do." /><Field label="Phone" name="phone" id="ed-phone" type="tel" defaultValue={edit.phone} />
          <button className="btn" type="submit">Save</button></Form></Modal>}
    </>
  );
}

const Bars = ({ rows, fmt = (v) => v }) => { const max = Math.max(1, ...rows.map((r) => r[1])); return rows.length ? <div className="grid" style={{ gap: 8 }}>{rows.map(([k, v]) => <div className="bar-row" key={k}><span>{k}</span><div className="bar-track" role="img" aria-label={`${k}: ${fmt(v)}`}><div className="bar-fill" style={{ width: (v / max) * 100 + '%' }} /></div><span className="tnum">{fmt(v)}</span></div>)}</div> : <div className="empty">No data yet.</div>; };
function Columns({ rows }) {
  if (!rows.length) return <div className="empty">No payments recorded yet.</div>;
  const W = 520, H = 220, L = 56, B = 28, T = 12, max = Math.max(...rows.map((r) => r[1])), nice = Math.pow(10, Math.floor(Math.log10(max))), top = Math.ceil(max / nice) * nice, slot = (W - L - 16) / rows.length, bw = Math.min(56, slot - 10);
  return (
    <svg className="chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Payments received by month">
      {[0, 0.25, 0.5, 0.75, 1].map((t) => { const v = top * t, y = H - B - (v / top) * (H - B - T); return <g key={t}><line className="axis" x1={L} x2={W - 6} y1={y} y2={y} /><text x={L - 6} y={y + 4} textAnchor="end">{v >= 1e6 ? (v / 1e6).toFixed(v % 1e6 ? 1 : 0) + 'M' : v.toLocaleString('en-US')}</text></g>; })}
      {rows.map(([k, v], i) => { const x = L + 10 + i * slot + (slot - bw) / 2, h = (v / top) * (H - B - T); return <g key={k}><rect x={x} y={H - B - h} width={bw} height={h} fill="var(--btn)" /><rect x={x} y={H - B - h} width={bw} height="3" fill="var(--yellow)" /><text x={x + bw / 2} y={H - 10} textAnchor="middle">{k}</text></g>; })}
    </svg>
  );
}
export function Reports() {
  const { db, user } = useStore(); const vis = db.matters.filter((m) => canSeeMatter(user, m)); const ids = new Set(vis.map((m) => m.id)); const fin = can(user, 'finance.reports');
  const by = (arr, f) => { const o = {}; arr.forEach((x) => { const k = f(x); o[k] = (o[k] || 0) + 1; }); return Object.entries(o).sort((a, b) => b[1] - a[1]); };
  const inv = db.invoices.filter((i) => ids.has(i.matterId) && i.status !== 'Cancelled'); const months = {}; db.payments.filter((p) => ids.has(p.matterId)).forEach((p) => { const k = p.date.slice(0, 7); months[k] = (months[k] || 0) + p.amount; });
  const area = {}; inv.forEach((i) => { const t = matterOf(db, i.matterId)?.type || 'Other'; area[t] = (area[t] || 0) + invTotal(i); }); const billed = inv.reduce((s, i) => s + invTotal(i), 0), coll = inv.reduce((s, i) => s + invPaid(db, i), 0); const od = inv.filter((i) => invState(db, i) === 'Overdue');
  return (
    <>
      <PageHead title="Reports and Analytics" sub="Calculated from the records this role can see." />
      {fin ? <div className="kpis"><Kpi value={num(billed)} label="Billed (TZS)" /><Kpi value={num(coll)} label="Collected (TZS)" /><Kpi urgent value={num(billed - coll)} label="Outstanding (TZS)" /></div> : <Note>Financial reports are limited to roles with finance access.</Note>}
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <Panel title="Matters by status"><Bars rows={by(vis, (m) => m.status)} /></Panel><Panel title="Matters by practice area"><Bars rows={by(vis, (m) => m.type)} /></Panel>
        {fin && <><Panel title="Revenue received by month (TZS)"><Columns rows={Object.entries(months).sort()} /></Panel><Panel title="Billed by practice area (TZS)"><Bars rows={Object.entries(area).sort((a, b) => b[1] - a[1])} fmt={num} /></Panel><Panel title="Overdue invoices">{od.length ? <div className="list">{od.map((i) => <div className="item" key={i.id}><span>{i.no} · {clientName(db, i.clientId)}</span><span className="tnum">{num(invBalance(db, i))}</span></div>)}</div> : <div className="empty">None overdue.</div>}</Panel></>}
        <Panel title="Client source"><Bars rows={by(db.clients.filter((c) => vis.some((m) => m.clientId === c.id)), (c) => c.source || 'Unknown')} /></Panel><Panel title="Enquiry source"><Bars rows={by(db.leads, (l) => l.source)} /></Panel>
      </div>
    </>
  );
}

export function Settings() {
  const { db, user, act, refresh } = useStore(); useEffect(() => { refresh(['audit']); }, []); // eslint-disable-line
  const [q, setQ] = useState(''); const st = db.settings; const edit = can(user, 'settings.write');
  const rows = db.audit.filter((a) => !q || norm(a.action + a.detail + a.userName).includes(norm(q))).slice(0, 120);
  return (
    <>
      <PageHead title="Settings and Audit" sub="Workflow settings and the record of what people did." />
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <Panel title="Workflow settings"><Form onSubmit={async (d) => { const rem = d.reminders.split(',').map((x) => parseInt(x, 10)).filter((x) => !isNaN(x) && x >= 0); const e = {}; if (!rem.length) e.reminders = 'Enter at least one number of days, for example 7, 3, 1, 0.'; if (!(d.maxFileMB > 0)) e.maxFileMB = 'Enter a size above zero.'; if (Object.keys(e).length) throw Object.assign(new Error('v'), { fields: e }); await act.saveSettings({ reminders: rem, maxFileMB: Number(d.maxFileMB), allowedTypes: d.allowedTypes.split(',').map((x) => x.trim().toLowerCase().replace('.', '')).filter(Boolean) }); toast('Settings saved.'); }}>
          <fieldset disabled={!edit} style={{ border: 0, padding: 0 }}><Field label="Court event reminders (days before, comma separated)" name="reminders" defaultValue={st.reminders.join(', ')} hint="0 means the morning of the event." /><Field label="Maximum file size (MB)" name="maxFileMB" type="number" defaultValue={st.maxFileMB} /><Field label="Accepted file types" name="allowedTypes" defaultValue={st.allowedTypes.join(', ')} />{edit ? <div><button className="btn sm" type="submit">Save settings</button></div> : <p className="muted small">Only a Super Admin can change these.</p>}</fieldset></Form></Panel>
      </div>
      <Panel title="Audit log" actions={<Search value={q} onChange={setQ} />}><Table heads={['When', 'User', 'Action', 'Detail']} empty="No audit events.">{rows.map((a) => <tr key={a.id}><td className="small tnum" style={{ whiteSpace: 'nowrap' }}>{fmtDateTime(a.at)}</td><td className="small">{a.userName}</td><td className="mono">{a.action}</td><td className="small">{a.detail}</td></tr>)}</Table></Panel>
    </>
  );
}
