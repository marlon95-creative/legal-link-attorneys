import { useEffect, useState } from 'react';
import { Link, navigate } from '../lib/router.jsx';
import { Field, Form, Note, PageHead, Panel, Pill, Search, Select, Table, Tabs, KV, Stages, toast, attempt } from '../components/ui.jsx';
import { MatterLink, clientName, dlPill, matterOf, prioPill, staffOptions, stateBadge, statusPill, userName, visibleMatters } from '../components/shared.jsx';
import { DocActions, DocPreview, DocTable, FINAL, UploadForm } from '../components/docs.jsx';
import { EventForm, MessageForm, TaskForm, TaskTable, Thread } from '../components/work.jsx';
import { useStore } from '../store.jsx';
import { can, canSeeMatter, isAdmin } from '../lib/roles.js';
import { DeleteBtn } from '../components/confirm.jsx';
import { CourtTab, TeamEdit } from '../components/court.jsx';
import { GenerateDoc } from '../components/generate.jsx';
import { findDuplicateClients } from '../lib/conflicts.js';
import { invBalance, invState, invTotal } from '../lib/finance.js';
import { DOC_FLOW, MATTER_STATUSES, MATTER_TYPES, MORTGAGE_FIELDS, MORTGAGE_FOLDERS, MORTGAGE_TYPE, PRACTICE_AREAS, PRIORITIES } from '../data/constants.js';
import { fmtDate, fmtDateTime, fmtSize, norm, num, todayISO } from '../lib/utils.js';

export function Matters() {
  const { db, user } = useStore(); const [f, setF] = useState({ q: '', status: '', type: '', lead: '', group: '' }); const set = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const list = visibleMatters(db, user).filter((m) => (!f.q || norm(m.title + (m.ref || '') + clientName(db, m.clientId) + m.externalNo).includes(norm(f.q))) && (!f.status || m.status === f.status) && (!f.type || m.type === f.type) && (!f.lead || m.lead === f.lead) && (!f.group || (f.group === 'active' ? !['Closed', 'Conflict Check'].includes(m.status) : f.group === 'pending' ? ['Conflict Check', 'Consultation', 'Engagement'].includes(m.status) : m.status === 'Closed')));
  return (
    <>
      <PageHead title="Matters / Cases" sub="Matters you are assigned to or have been granted access to.">{can(user, 'case.open') && <Link className="btn" to="/portal/matters/new">Open New Case</Link>}</PageHead>
      <div className="panel"><div className="body">
        <div className="tabs">{[['', 'All'], ['active', 'Active'], ['pending', 'Pending'], ['closed', 'Closed']].map(([k, n]) => <button key={k} aria-selected={f.group === k} onClick={() => set('group')(k)}>{n}</button>)}</div>
        <div className="toolbar"><Search value={f.q} onChange={set('q')} /><Select label="Status" value={f.status} onChange={set('status')} options={MATTER_STATUSES} /><Select label="Type" value={f.type} onChange={set('type')} options={MATTER_TYPES.map((x) => x[0])} /><Select label="Lead advocate" value={f.lead} onChange={set('lead')} options={staffOptions(db, ['partner', 'advocate'])} /></div>
      </div></div>
      <Table heads={['Matter', 'Client', 'Type', 'Status', 'Priority', 'Lead']} empty="No matters match these filters.">
        {list.map((m) => <tr key={m.id}><td><MatterLink m={m} /></td><td>{clientName(db, m.clientId)}</td><td className="small">{m.type}</td><td>{statusPill(m.status)}{m.approval.state === 'Pending' && <><br /><Pill kind="warn">Awaiting approval</Pill></>}</td><td>{prioPill(m.priority)}</td><td className="small">{userName(db, m.lead)}</td></tr>)}
      </Table>
    </>
  );
}

const TYPE_FOR = Object.fromEntries(PRACTICE_AREAS.map(([n], i) => [n, [MORTGAGE_TYPE, 'Litigation', 'Corporate & Commercial', 'Land & Property', 'Family & Succession', 'Employment & Labour', 'Notarial Services'][i]]));
const partiesOf = (d) => { const o = []; if (d.partyA?.trim()) o.push({ role: 'Applicant / Plaintiff', name: d.partyA.trim() }); if (d.partyB?.trim()) o.push({ role: 'Respondent / Defendant', name: d.partyB.trim() }); (d.partyC || '').split('\n').map((x) => x.trim()).filter(Boolean).forEach((n) => o.push({ role: 'Opposing / related party', name: n })); return o; };

export function NewCase({ query }) {
  const { db, user, act } = useStore(); const lead = db.leads.find((l) => l.id === query.get('lead')); const preClient = query.get('client') || '';
  const [mode, setMode] = useState(lead ? 'new' : 'existing'); const [type, setType] = useState(lead ? TYPE_FOR[lead.service] || '' : ''); const [cc, setCc] = useState(null); const [ccErr, setCcErr] = useState('');
  const [dups, setDups] = useState([]); const [nc, setNc] = useState({ name: lead?.name || '', email: lead?.email || '' });
  const form = () => document.getElementById('newcase'); const read = () => Object.fromEntries(new FormData(form()));
  const runCheck = async () => {
    const d = read(); const parties = partiesOf(d); const cid = mode === 'new' ? null : d.clientId; const nm = mode === 'new' ? d.nc_name : clientName(db, cid);
    if (!nm || nm === '—') { setCcErr(mode === 'new' ? 'Enter the client name first.' : 'Choose the client first.'); return; } setCcErr('');
    try { setCc(await act.checkConflicts([nm, ...parties.map((p) => p.name)], cid)); } catch (e) { setCcErr(e.message); }
  };
  const onName = (e) => { const v = { ...nc, name: e.target.value }; setNc(v); setDups(findDuplicateClients(db, v.name, v)); };
  const submit = async (d) => {
    const errs = {}; if (!d.title?.trim()) errs.title = 'Enter a matter title.'; if (!d.type) errs.type = 'Choose a matter type.'; if (!d.lead) errs.lead = 'Choose a lead advocate.';
    if (mode === 'existing' && !d.clientId) errs.clientId = 'Choose a client.'; if (mode === 'new' && !d.nc_name?.trim()) errs.nc_name = 'Enter the client name.';
    if (Object.keys(errs).length) { const e = new Error('v'); e.fields = errs; throw e; }
    if (!cc) { toast('Run the conflict check before opening the case.', true); return; }
    let clientId = d.clientId;
    if (mode === 'new') {
      if (dups.length && !d.confirmNotDuplicate) { toast('Possible duplicate client. Open the match or confirm this is a different client.', true); return; }
      clientId = await act.createClient({ type: d.nc_type, name: d.nc_name, phone: d.nc_phone, email: d.nc_email, regNo: d.nc_regNo, source: d.nc_source });
    }
    const r = await act.openMatter({ ...d, clientId, parties: partiesOf(d), team: d.team ? [d.team] : [], leadId: lead?.id });
    toast(r.pending ? 'Case saved and sent to the Super Admin for conflict approval.' : 'Case opened.'); navigate('/portal/matters/' + r.id);
  };
  const leads = staffOptions(db, ['partner', 'advocate']);
  return (
    <>
      <PageHead title="Open New Case" sub="Search for duplicates, check conflicts of interest, then open the matter." />
      <Form id="newcase" className="grid" onSubmit={submit}>
        <fieldset><legend>1. Client</legend>
          <div className="field"><span className="lbl">Client</span><div style={{ display: 'flex', gap: 18, flexWrap: 'wrap' }}>
            <label><input type="radio" checked={mode === 'existing'} onChange={() => { setMode('existing'); setCc(null); }} /> Existing client</label><label><input type="radio" checked={mode === 'new'} onChange={() => { setMode('new'); setCc(null); }} /> New client</label></div></div>
          {mode === 'existing' ? <Field label="Choose client" name="clientId" defaultValue={preClient} onChange={() => setCc(null)} options={[['', 'Select a client…'], ...db.clients.map((c) => [c.id, `${c.name} (${c.type})`])]} /> : <>
            <div className="row"><Field label="Client type" name="nc_type" options={['Individual', 'Corporate']} /><Field label="Full name or company name" name="nc_name" defaultValue={lead?.name} onChange={onName} autoComplete="off" /></div>
            {dups.length > 0 && <Note role="alert"><strong>Possible existing clients</strong><div className="list">{dups.map((x) => <div className="item" key={x.client.id}><span>{x.client.name} <span className="muted small">({x.why})</span></span><button type="button" className="btn ghost sm" onClick={() => { setMode('existing'); setDups([]); setCc(null); setTimeout(() => { const s = document.getElementById('f-clientId'); if (s) s.value = x.client.id; }, 0); }}>Use this client</button></div>)}</div><label style={{ display: 'flex', gap: 8, marginTop: 8 }}><input type="checkbox" name="confirmNotDuplicate" value="1" /> This is a different client; create a new record</label></Note>}
            <div className="row"><Field label="Phone" name="nc_phone" type="tel" defaultValue={lead?.phone} /><Field label="Email" name="nc_email" type="email" defaultValue={lead?.email} onChange={(e) => { const v = { ...nc, email: e.target.value }; setNc(v); setDups(findDuplicateClients(db, v.name, v)); }} /></div>
            <div className="row"><Field label="Registration number (corporate)" name="nc_regNo" /><Field label="Referral source" name="nc_source" options={['Website', 'Referral', 'Walk-in', 'Existing client', 'Other']} defaultValue={lead ? 'Website' : 'Referral'} /></div></>}
        </fieldset>
        <fieldset><legend>2. Case details</legend>
          <div className="row"><Field label="Matter title" name="title" required defaultValue={lead ? `${lead.name}: ${lead.service}` : ''} /><Field label="Matter type" name="type" required defaultValue={type} onChange={(e) => setType(e.target.value)} options={[['', 'Choose…'], ...MATTER_TYPES.map((x) => x[0])]} /></div>
          {type === MORTGAGE_TYPE && <Note>This is a Mortgage / Conveyancing matter. The particulars form and the required document folders open automatically after the case is created.</Note>}
          <Field label="Description" name="desc" type="textarea" defaultValue={lead?.description} /><Field label="Date received" name="received" type="date" defaultValue={todayISO()} />
        </fieldset>
        <fieldset><legend>3. Parties</legend>
          <div className="row"><Field label="Applicant / plaintiff / borrower" name="partyA" onChange={() => setCc(null)} /><Field label="Respondent / defendant / lender" name="partyB" onChange={() => setCc(null)} /></div>
          <Field label="Opposing and related parties, directors" name="partyC" type="textarea" hint="One name per line. These are included in the conflict check." onChange={() => setCc(null)} />
        </fieldset>
        <fieldset><legend>4. Court or authority</legend><div className="row"><Field label="Court, tribunal, registry or authority" name="court" /><Field label="External case number (if known)" name="externalNo" /></div></fieldset>
        <fieldset><legend>5. Assignment</legend><div className="row"><Field label="Lead advocate" name="lead" required defaultValue={user.id} options={[['', 'Choose…'], ...leads]} /><Field label="Supporting staff" name="team" options={[['', 'None'], ...staffOptions(db, ['advocate', 'assistant'])]} /></div></fieldset>
        <fieldset><legend>6. Dates, priority and administration</legend>
          <div className="row"><Field label="Priority" name="priority" options={PRIORITIES} defaultValue="Normal" /><Field label="Expected completion" name="expected" type="date" /><Field label="Billing arrangement" name="billing" options={['Hourly', 'Fixed fee', 'Retainer', 'To be agreed']} /></div>
          <div className="row"><Field label="Next action" name="nextAction" /><Field label="Internal notes" name="notes" type="textarea" /></div>
          <p className="muted small">Pleadings, contracts, evidence and instructions are uploaded in the matter workspace once the case exists.</p>
        </fieldset>
        <fieldset><legend>7. Conflict of interest check</legend>
          <div><button type="button" className="btn ghost" onClick={runCheck}>Run conflict check</button></div>
          <div aria-live="polite">
            {ccErr && <div className="err">{ccErr}</div>}
            {!cc && !ccErr && <p className="muted small">Required before the case can be opened.</p>}
            {cc && cc.length === 0 && <Note kind="ok" role="status">No conflicts found against existing clients, contacts and parties.</Note>}
            {cc && cc.length > 0 && <Note kind="bad" role="alert"><strong>{cc.length} potential conflict{cc.length > 1 ? 's' : ''} found</strong><Table heads={['Name checked', 'Matches', 'Relationship', 'Level']}>{cc.map((h, i) => <tr key={i}><td>{h.name}</td><td>{h.with}</td><td>{h.role}</td><td><Pill kind={h.level === 'Exact' ? 'bad' : 'warn'}>{h.level}</Pill></td></tr>)}</Table></Note>}
          </div>
          {cc && cc.length > 0 && <Field label="How were the potential conflicts reviewed?" name="conflictNote" type="textarea" hint="Cases with potential conflicts need Super Admin approval unless a partner is opening them." />}
        </fieldset>
        <div className="toolbar"><button className="btn" type="submit">Open case</button><Link className="btn ghost" to="/portal/matters">Cancel</Link></div>
      </Form>
    </>
  );
}

const slotState = (db, mid, f) => { const docs = db.documents.filter((d) => d.matterId === mid && d.folder === f.key); if (!docs.length) return f.req ? 'Missing' : 'Optional'; if (docs.every((d) => FINAL.includes(d.status))) return 'Approved'; if (docs.some((d) => ['Advocate Review', 'Senior Review', 'Partner Approval'].includes(d.status))) return 'Under Review'; return 'Uploaded'; };
const slotPill = (s) => <Pill kind={s === 'Missing' ? 'bad' : s === 'Approved' ? 'ok' : s === 'Under Review' ? 'warn' : s === 'Uploaded' ? 'info' : ''}>{s}</Pill>;
const STAGES = ['Instructions', 'Document collection', 'Title search', 'Consents', 'Valuation', 'Drafting and execution', 'Registration', 'Completed'];

export function MortgageList() {
  const { db, user } = useStore(); const ms = visibleMatters(db, user).filter((m) => m.type === MORTGAGE_TYPE);
  return (
    <>
      <PageHead title="Mortgage / Conveyancing" sub="Forms 99, 29, 30, 54 and 40, debentures, variations, searches, consents, valuation and registration.">{can(user, 'case.open') && <Link className="btn" to="/portal/matters/new">Open New Case</Link>}</PageHead>
      <Table heads={['Matter', 'Stage', 'Required folders filled', 'Approved', 'Missing', 'Next action']} empty="No mortgage matters.">
        {ms.map((m) => { const s = MORTGAGE_FOLDERS.filter((f) => f.req).map((f) => slotState(db, m.id, f)); const miss = s.filter((x) => x === 'Missing').length; return <tr key={m.id}><td><MatterLink m={m} tab="mortgage" /></td><td>{m.mortgage?.stage || '—'}</td><td className="tnum">{s.length - miss} of {s.length}</td><td className="tnum">{s.filter((x) => x === 'Approved').length}</td><td>{miss ? <Pill kind="bad">{miss} missing</Pill> : <Pill kind="ok">Complete</Pill>}</td><td className="small">{m.mortgage?.nextAction || '—'}</td></tr>; })}
      </Table>
    </>
  );
}

function MortgageTab({ m }) {
  const { db, user, act } = useStore(); const mg = m.mortgage || {}; const slots = MORTGAGE_FOLDERS.map((f) => ({ f, s: slotState(db, m.id, f) })); const missing = slots.filter((x) => x.s === 'Missing'); const si = STAGES.indexOf(mg.stage); const edit = can(user, 'matters.update'); const [pv, setPv] = useState(null);
  const DATES = ['valuationDate', 'lodgement', 'expected', 'nextDeadline']; const AREAS = ['conditions', 'instructions', 'encumbrances'];
  return (
    <div className="grid">
      <Panel title="Progress and missing items"><Stages items={STAGES} doneBefore={si} />
        {missing.length ? <Note kind="bad" role="status"><strong>{missing.length} required item{missing.length > 1 ? 's' : ''} missing:</strong> {missing.map((x) => x.f.key).join(', ')}.</Note> : <Note kind="ok">All required folders contain at least one document.</Note>}
        {mg.conditions && <Note><strong>Conditions:</strong> {mg.conditions}</Note>}</Panel>
      <section className="panel"><header><h3>Document folders</h3></header><div className="body"><div className="grid g2">
        {slots.map(({ f, s }) => { const docs = db.documents.filter((d) => d.matterId === m.id && d.folder === f.key); return (
          <div className="slot" key={f.key}><header><strong>{f.key}</strong>{slotPill(s)}</header>
            <div className="files">{docs.map((d) => { const v = d.versions[d.versions.length - 1]; return <div className="fileline" key={d.id}><span>{d.name} · v{d.versions.length}<br /><span className="muted">{d.status} · {userName(db, v.by)} · {fmtDate(v.at)}</span></span><DocActions d={d} onPreview={setPv} /></div>; })}{!docs.length && <div className="muted small">{f.req ? 'Required. Nothing uploaded.' : 'Optional.'}</div>}</div>
            {can(user, 'docs.upload') && <UploadForm matterId={m.id} folder={f.key} compact />}</div>); })}
      </div></div></section>
      {pv && <DocPreview doc={db.documents.find((x) => x.id === pv.id) || pv} onClose={() => setPv(null)} />}
      <Form onSubmit={async (d) => { const data = {}; Object.entries(d).forEach(([k, v]) => { data[k.replace(/^mg_/, '')] = v; }); await act.saveMortgage(m.id, data); toast('Mortgage particulars saved.'); }}>
        {Object.entries(MORTGAGE_FIELDS).map(([g, fl]) => <fieldset key={g} disabled={!edit}><legend>Mortgage issues and particulars: {g}</legend><div className="row">{fl.map(([k, l]) => <Field key={k} label={l} name={'mg_' + k} id={'mg-' + k} defaultValue={mg[k] || ''} type={DATES.includes(k) ? 'date' : AREAS.includes(k) ? 'textarea' : 'text'} options={k === 'stage' ? [['', 'Choose…'], ...STAGES] : undefined} />)}</div></fieldset>)}
        {edit && <div><button className="btn" type="submit">Save particulars</button></div>}
      </Form>
    </div>
  );
}

function Overview({ m }) {
  const { db, user, act } = useStore(); const nx = db.events.filter((e) => e.matterId === m.id && e.date >= todayISO()).sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time))[0]; const dls = db.deadlines.filter((d) => d.matterId === m.id && d.status === 'Open');
  return (
    <div className="grid g2" style={{ alignItems: 'start' }}>
      <Panel title="Matter details"><KV rows={[['Client', clientName(db, m.clientId)], ['Type', m.type], ['Description', m.desc], ['Court / authority', m.court], ['External case number', m.externalNo], ['Date received', fmtDate(m.received)], ['Billing arrangement', m.billing], ['Expected completion', m.expected && fmtDate(m.expected)], ['Next hearing', nx && `${fmtDate(nx.date)} ${nx.time}`]]} />
        {can(user, 'matters.update') && m.approval.state !== 'Pending' && <div className="field"><label htmlFor="m-status">Status</label><select id="m-status" value={m.status} onChange={(e) => attempt(async () => { await act.setMatter(m.id, { status: e.target.value }); toast('Status updated.'); })}>{MATTER_STATUSES.map((s) => <option key={s}>{s}</option>)}</select></div>}</Panel>
      <Panel title="Parties"><div className="list">{m.parties.map((p, i) => <div className="item" key={i}><span className="muted">{p.role}</span><span className="t">{p.name}</span></div>)}{!m.parties.length && <div className="muted">No parties recorded.</div>}</div></Panel>
      <Panel title="Team and access"><div className="list"><div className="item"><span className="muted">Lead advocate</span><span className="t">{userName(db, m.lead)}</span></div>
        {m.team.filter((x) => x !== m.lead).map((x) => <div className="item" key={x}><span className="muted">Team</span><span className="t">{userName(db, x)}</span></div>)}
        {m.grants.map((x) => <div className="item" key={x}><span className="muted">Access granted</span><span className="t">{userName(db, x)} {can(user, 'matters.grant') && <button className="linkbtn small" onClick={() => attempt(() => act.grantAccess(m.id, x, false))}>Revoke</button>}</span></div>)}</div>
        {can(user, 'matters.grant') && <div className="field"><label htmlFor="grant">Grant matter-level access</label><select id="grant" value="" onChange={(e) => { if (e.target.value) attempt(async () => { await act.grantAccess(m.id, e.target.value, true); toast('Access granted.'); }); }}><option value="">Choose a staff member…</option>{staffOptions(db).filter(([x]) => !m.team.includes(x) && !m.grants.includes(x)).map(([x, n]) => <option key={x} value={x}>{n}</option>)}</select></div>}</Panel>
      <Panel title="Conflict check record"><p>{m.conflict.decision}</p>{m.conflict.hits.length > 0 && <div className="list">{m.conflict.hits.map((h, i) => <div className="item" key={i}><span>{h.name} matched {h.with}<div className="muted small">{h.role}</div></span><Pill kind={h.level === 'Exact' ? 'bad' : 'warn'}>{h.level}</Pill></div>)}</div>}{m.conflict.note && <p className="muted small">Review note: {m.conflict.note}</p>}</Panel>
      <Panel title="Open deadlines">{dls.length ? <div className="list">{dls.map((d) => <div className="item" key={d.id}><span>{d.title}</span>{dlPill(d)}</div>)}</div> : <div className="muted">None.</div>}</Panel>
    </div>
  );
}

function FinanceTab({ m }) {
  const { db, user, act } = useStore(); const bill = can(user, 'billing.write'); const t = db.time.filter((x) => x.matterId === m.id); const inv = db.invoices.filter((i) => i.matterId === m.id); const ex = db.expenses.filter((x) => x.matterId === m.id); const pay = db.payments.filter((x) => x.matterId === m.id);
  return (
    <div className="grid">
      <Panel title="Time entries">{can(user, 'work.rw') && <Form reset onSubmit={async (d) => { await act.addTime({ matterId: m.id, ...d }); toast('Time entry added.'); }}><div className="row"><Field label="Date" name="date" type="date" id="f-t-date" defaultValue={todayISO()} /><Field label="Hours" name="hours" type="number" id="f-t-hours" step="0.25" min="0" /><Field label="Rate (TZS / hour)" name="rate" type="number" id="f-t-rate" defaultValue={150000} /><Field label="Work done" name="desc" id="f-t-desc" /></div><div><button className="btn sm" type="submit">Add time</button></div></Form>}
        <Table heads={['Date', 'Staff', 'Work', { t: 'Hours', num: true }, { t: 'Amount (TZS)', num: true }]} empty="No time recorded.">{t.map((x) => <tr key={x.id}><td>{fmtDate(x.date)}</td><td>{userName(db, x.userId)}</td><td>{x.desc}</td><td className="num">{x.hours}</td><td className="num">{num(x.hours * x.rate)}</td></tr>)}</Table></Panel>
      <Panel title="Invoices" actions={bill && <Link className="btn sm" to={`/portal/billing?matter=${m.id}`}>Create invoice</Link>}><Table heads={['Invoice', 'Issued', 'Due', { t: 'Total', num: true }, { t: 'Balance', num: true }, 'State']} empty="No invoices for this matter.">{inv.map((i) => <tr key={i.id}><td className="mono">{i.no}</td><td>{fmtDate(i.issued)}</td><td>{fmtDate(i.due)}</td><td className="num">{num(invTotal(i))}</td><td className="num">{num(invBalance(db, i))}</td><td>{stateBadge(invState(db, i))}</td></tr>)}</Table></Panel>
      <Panel title="Expenses">{bill && <Form reset onSubmit={async (d) => { await act.addExpense({ matterId: m.id, ...d, billable: !!d.billable }); toast('Expense added.'); }}><div className="row"><Field label="Description" name="desc" id="f-x-desc" /><Field label="Amount (TZS)" name="amount" type="number" id="f-x-amt" /><Field label="Date" name="date" type="date" id="f-x-date" defaultValue={todayISO()} /></div><label style={{ display: 'flex', gap: 8 }}><input type="checkbox" name="billable" value="1" defaultChecked /> Billable to client</label><div><button className="btn sm" type="submit">Add expense</button></div></Form>}
        <Table heads={['Date', 'Expense', 'Billable', { t: 'Amount (TZS)', num: true }]} empty="No expenses.">{ex.map((e) => <tr key={e.id}><td>{fmtDate(e.date)}</td><td>{e.desc}</td><td>{e.billable ? 'Yes' : 'No'}</td><td className="num">{num(e.amount)}</td></tr>)}</Table></Panel>
      <Panel title="Payments"><Table heads={['Receipt', 'Date', 'Invoice', 'Method', { t: 'Amount (TZS)', num: true }]} empty="No payments recorded.">{pay.map((p) => <tr key={p.id}><td className="mono">{p.receiptNo}</td><td>{fmtDate(p.date)}</td><td className="mono">{db.invoices.find((i) => i.id === p.invoiceId)?.no}</td><td>{p.method}</td><td className="num">{num(p.amount)}</td></tr>)}</Table></Panel>
    </div>
  );
}

export function MatterWorkspace({ params, query }) {
  const { db, user, act } = useStore(); const m = db.matters.find((x) => x.id === params.id); const [noteTxt, setNoteTxt] = useState(''); const [gen, setGen] = useState(false);
  const wantMsgs = query.get('tab') === 'correspondence';
  useEffect(() => { if (m && wantMsgs) act.markRead(m.id).catch(() => {}); }, [m?.id, wantMsgs, db.messages]); // eslint-disable-line
  if (!m || !canSeeMatter(user, m)) return <Note kind="bad" role="alert"><strong>Access denied.</strong> This matter does not exist or you have not been granted access to it.</Note>;
  const tabs = [['overview', 'Overview'], ...(m.type === MORTGAGE_TYPE ? [['mortgage', 'Mortgage']] : []), ...(can(user, 'docs.read') ? [['documents', 'Documents']] : []), ['hearings', 'Hearings'], ['court', 'Court and decision'], ['tasks', 'Tasks'], ['notes', 'Notes'], ...(can(user, 'comms.rw') ? [['correspondence', 'Correspondence']] : []), ...(can(user, 'billing.read') ? [['finance', 'Time and billing']] : []), ...(isAdmin(user) ? [['activity', 'Activity history']] : [])];
  let tab = query.get('tab') || 'overview'; if (!tabs.some((t) => t[0] === tab)) tab = 'overview';
  const docs = db.documents.filter((d) => d.matterId === m.id); const folders = [...new Set(['Pleadings', 'Evidence', 'Contracts', 'Instructions', 'Correspondence', 'Court orders', 'Other', ...docs.map((d) => d.folder)])];
  const ids = new Set([m.id, ...docs.map((d) => d.id), ...db.tasks.filter((t) => t.matterId === m.id).map((t) => t.id), ...db.invoices.filter((i) => i.matterId === m.id).map((i) => i.id), ...db.deadlines.filter((d) => d.matterId === m.id).map((d) => d.id)]);
  return (
    <>
      <PageHead title={m.title} sub={`${m.ref || 'Reference allocated on approval'} · ${clientName(db, m.clientId)} · ${m.type}`}>{statusPill(m.status)} {prioPill(m.priority)} <DeleteBtn what="this case with its tasks, documents and billing" onDelete={() => act.deleteMatter(m.id)} /></PageHead>
      {m.approval.state === 'Pending' && <Note kind="bad" role="alert"><strong>Awaiting conflict approval.</strong> The conflict check found {m.conflict.hits.length} potential conflict(s). The matter reference is allocated on approval. {can(user, 'case.approve') && <button className="btn sm" onClick={() => attempt(async () => { await act.approveMatter(m.id); toast('Approved. Matter reference allocated.'); })}>Approve and open matter</button>}</Note>}
      <Tabs tabs={tabs} current={tab} hrefFor={(k) => `/portal/matters/${m.id}?tab=${k}`} />
      {tab === 'overview' && <><Overview m={m} /><TeamEdit m={m} /></>}
      {tab === 'court' && <CourtTab m={m} />}
      {tab === 'mortgage' && <MortgageTab m={m} />}
      {tab === 'documents' && <>{can(user, 'docs.upload') && <Panel title="Upload a document"><UploadForm matterId={m.id} folders={folders} /><div><button className="btn ghost sm" onClick={() => setGen(true)}>Generate a document from a template</button></div></Panel>}{gen && <GenerateDoc matterId={m.id} onClose={() => setGen(false)} />}<DocTable docs={docs} /><p className="muted small">Uploading a file does not make it legally valid. Documents become final only after review: {DOC_FLOW.join(', ')}.</p></>}
      {tab === 'hearings' && <>{can(user, 'work.rw') && <Panel title="Add court event or appointment"><EventForm matterId={m.id} /></Panel>}
        <Table heads={['When', 'Event', 'Court / location', 'Staff', 'Outcome and next date']} empty="No events for this matter.">{db.events.filter((e) => e.matterId === m.id).sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time)).map((e) => <EventRow key={e.id} e={e} />)}</Table></>}
      {tab === 'tasks' && <>{can(user, 'work.rw') && <Panel title="Add task"><TaskForm matterId={m.id} /></Panel>}<TaskTable tasks={db.tasks.filter((t) => t.matterId === m.id)} /></>}
      {tab === 'notes' && <>{can(user, 'comms.rw') && <Form reset onSubmit={async (d) => { if (!d.text.trim()) throw Object.assign(new Error('v'), { fields: { text: 'Write a note first.' } }); await act.addNote(m.id, d.text.trim()); }}><Field label="Add a note" name="text" type="textarea" /><div><button className="btn sm" type="submit">Save note</button></div></Form>}<div className="list">{m.notes.map((n, i) => <div className="item" key={i}><div><div>{n.t}</div><div className="muted small">{userName(db, n.by)} · {fmtDateTime(n.at)}</div></div><DeleteBtn what="this note" onDelete={() => act.deleteNote(m.id, i)} /></div>)}{!m.notes.length && <div className="empty">No notes.</div>}</div></>}
      {tab === 'correspondence' && <><Thread msgs={db.messages.filter((g) => g.matterId === m.id)} /><MessageForm matterId={m.id} /></>}
      {tab === 'finance' && <FinanceTab m={m} />}
      {tab === 'activity' && <div className="timeline">{db.audit.filter((a) => ids.has(a.entityId)).slice(0, 60).map((a) => <div className="ev" key={a.id}><div><strong>{a.action}</strong> {a.detail}</div><div className="muted small">{a.userName} · {fmtDateTime(a.at)}</div></div>)}</div>}
    </>
  );
}
function EventRow({ e }) {
  const { db, user, act } = useStore();
  return (
    <tr><td className="tnum">{fmtDate(e.date)}<br />{e.time}</td><td><Pill kind={e.kind === 'Appointment' ? '' : 'info'}>{e.kind}</Pill><div className="small muted">{e.docs && 'Documents: ' + e.docs}</div></td><td className="small">{e.court || e.location}<br />{e.caseNo} {e.judge && '· ' + e.judge}</td><td className="small">{userName(db, e.advocate)}{e.clerk && <><br />Clerk: {userName(db, e.clerk)}</>}<div><DeleteBtn what="this event" onDelete={() => act.deleteEvent(e.id)} /></div></td>
      <td>{e.outcome ? <>{e.outcome}{e.nextDate && <><br /><span className="muted small">Next: {fmtDate(e.nextDate)}</span></>}</> : can(user, 'work.rw') ? <Form className="toolbar" onSubmit={async (d) => { if (!d.outcome.trim()) throw Object.assign(new Error('v'), { fields: { outcome: 'Enter the outcome.' } }); await act.setEvent(e.id, { outcome: d.outcome, nextDate: d.nextDate }); toast('Outcome recorded.'); }}><input type="text" name="outcome" placeholder="Outcome" aria-label="Outcome" /><input type="date" name="nextDate" aria-label="Next date" /><button className="btn sm" type="submit">Save</button></Form> : '—'}</td></tr>
  );
}
