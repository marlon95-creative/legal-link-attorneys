import { useState } from 'react';
import { Link, navigate } from '../lib/router.jsx';
import { Field, Form, Modal, Note, PageHead, Panel, Pill, Search, Select, Table, Tabs, KV, toast, attempt } from '../components/ui.jsx';
import { MatterLink, clientName, matterOf, stateBadge, statusPill, userName } from '../components/shared.jsx';
import { useStore } from '../store.jsx';
import { can, canSeeMatter } from '../lib/roles.js';
import { DeleteBtn } from '../components/confirm.jsx';
import { DocTable, ClientUpload } from '../components/docs.jsx';
import { GenerateDoc } from '../components/generate.jsx';
import { findDuplicateClients } from '../lib/conflicts.js';
import { clientBalance, invBalance, invPaid, invState, invTotal } from '../lib/finance.js';
import { fmtDate, fmtDateTime, norm, num } from '../lib/utils.js';

export function ClientForm({ onDone }) {
  const { db, act } = useStore(); const [type, setType] = useState('Individual'); const [dups, setDups] = useState([]); const [vals, setVals] = useState({});
  const check = (k) => (e) => { const v = { ...vals, [k]: e.target.value }; setVals(v); setDups(v.name ? findDuplicateClients(db, v.name, v) : []); };
  return (
    <Form onSubmit={async (d) => { if (dups.length && !d.confirmNotDuplicate) { toast('Possible duplicate found. Review the matches or confirm this is a different client.', true); return; } const id = await act.createClient(d); toast('Client created.'); onDone(id); }}>
      <div className="row"><Field label="Client type" name="type" options={['Individual', 'Corporate']} onChange={(e) => setType(e.target.value)} /><Field label="Full name or company name" name="name" required onChange={check('name')} autoComplete="off" /></div>
      {dups.length > 0 && <Note role="alert"><strong>Possible existing clients</strong><div className="list">{dups.map((x) => <div className="item" key={x.client.id}><div>{x.client.name} <span className="muted small">({x.why})</span><div className="muted small">{x.client.phone} · {x.client.email}</div></div><Link className="btn ghost sm" to={`/portal/clients/${x.client.id}`}>Open</Link></div>)}</div><label style={{ display: 'flex', gap: 8, marginTop: 8 }}><input type="checkbox" name="confirmNotDuplicate" value="1" /> This is a different client; create a new record</label></Note>}
      <div className="row"><Field label="Phone" name="phone" type="tel" required onChange={check('phone')} /><Field label="Email" name="email" type="email" onChange={check('email')} /></div>
      <Field label="Address" name="address" />
      {type === 'Corporate' ? <div className="row"><Field label="Registration number" name="regNo" required onChange={check('regNo')} /><Field label="TIN" name="tin" /></div> : <Field label="Identification details" name="idDetails" hint="Collect only where legally required for the matter." />}
      <div className="row"><Field label="Referral source" name="source" options={['Website', 'Referral', 'Walk-in', 'Existing client', 'Other']} /></div>
      <Field label="Notes" name="notes" type="textarea" />
      <div><button className="btn" type="submit">Save client</button></div>
    </Form>
  );
}

export function Clients() {
  const { db, user } = useStore(); const [q, setQ] = useState(''); const [t, setT] = useState(''); const [open, setOpen] = useState(false);
  const list = db.clients.filter((c) => (!q || norm(c.name + c.email + c.phone + (c.regNo || '')).includes(norm(q))) && (!t || c.type === t)); const bill = can(user, 'billing.read');
  return (
    <>
      <PageHead title="Clients" sub="One profile per client, reused across every matter.">{can(user, 'clients.write') && <button className="btn" onClick={() => setOpen(true)}>New client</button>}</PageHead>
      <div className="panel"><div className="body"><div className="toolbar"><Search value={q} onChange={setQ} /><Select label="Type" value={t} onChange={setT} options={['Individual', 'Corporate']} /></div></div></div>
      <Table heads={['Name', 'Type', 'Contact', 'Matters', ...(bill ? [{ t: 'Balance (TZS)', num: true }] : [])]} empty="No clients match.">
        {list.map((c) => <tr key={c.id}><td><Link to={`/portal/clients/${c.id}`}><strong>{c.name}</strong></Link></td><td><Pill kind={c.type === 'Corporate' ? 'info' : ''}>{c.type}</Pill></td><td className="small">{c.phone}<br />{c.email}</td><td>{db.matters.filter((m) => m.clientId === c.id && canSeeMatter(user, m)).length}</td>{bill && <td className="num">{num(clientBalance(db, c.id))}</td>}</tr>)}
      </Table>
      {open && <Modal title="New client" onClose={() => setOpen(false)}><ClientForm onDone={(id) => { setOpen(false); navigate('/portal/clients/' + id); }} /></Modal>}
    </>
  );
}

export function ClientDetail({ params }) {
  const { db, user, act } = useStore(); const c = db.clients.find((x) => x.id === params.id); const [tab, setTab] = useState('matters');
  if (!c) return <Note kind="bad">Client not found.</Note>;
  const ms = db.matters.filter((m) => m.clientId === c.id && canSeeMatter(user, m)); const ids = new Set(ms.map((m) => m.id));
  const tabs = [['matters', 'Matters'], ['documents', 'Documents'], ['comms', 'Communications'], ...(can(user, 'billing.read') ? [['billing', 'Billing history']] : [])];
  return (
    <>
      <PageHead title={c.name} sub={`${c.type} client since ${fmtDate(c.createdAt)}`}>{can(user, 'case.open') && <Link className="btn" to={`/portal/matters/new?client=${c.id}`}>Open New Case</Link>} <DeleteBtn what={`${c.name} with all their cases, documents and billing`} onDelete={async (cascade) => { await act.deleteClient(c.id, cascade); navigate('/portal/clients'); }} /></PageHead>
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <Panel title="Profile"><KV rows={[['Phone', c.phone], ['Email', c.email], ['Address', c.address], ['Referral source', c.source], ...(c.type === 'Corporate' ? [['Registration number', c.regNo], ['TIN', c.tin]] : [['Identification', c.idDetails || 'Not recorded']]), ['Notes', c.notes]]} /></Panel>
        <Panel title={c.type === 'Corporate' ? 'Directors and individuals linked to this company' : 'Related contacts'}><Contacts c={c} /></Panel>
      </div>
      <Tabs tabs={tabs} current={tab} onPick={setTab} />
      {tab === 'matters' && <Table heads={['Matter', 'Type', 'Status', 'Lead']} empty="No matters you can access.">{ms.map((m) => <tr key={m.id}><td><MatterLink m={m} /></td><td>{m.type}</td><td>{statusPill(m.status)}</td><td>{userName(db, m.lead)}</td></tr>)}</Table>}
      {tab === 'documents' && (can(user, 'docs.read') ? <ClientDocs c={c} ids={ids} /> : <Note>Documents are not available to you.</Note>)}
      {tab === 'comms' && (can(user, 'comms.rw') ? <Table heads={['When', 'From', 'Matter', 'Message']} empty="No messages.">{db.messages.filter((g) => ids.has(g.matterId)).sort((a, b) => b.at.localeCompare(a.at)).map((g) => <tr key={g.id}><td className="small">{fmtDateTime(g.at)}</td><td>{userName(db, g.authorId)} {g.internal && <Pill>Team note</Pill>}</td><td className="small">{matterOf(db, g.matterId).title}</td><td>{g.body}</td></tr>)}</Table> : <Note>Your role does not include communications.</Note>)}
      {tab === 'billing' && <Table heads={['Invoice', 'Issued', { t: 'Total', num: true }, { t: 'Paid', num: true }, { t: 'Balance', num: true }, 'State']} empty="No invoices.">{db.invoices.filter((i) => i.clientId === c.id).map((i) => <tr key={i.id}><td className="mono">{i.no}</td><td>{fmtDate(i.issued)}</td><td className="num">{num(invTotal(i))}</td><td className="num">{num(invPaid(db, i))}</td><td className="num">{num(invBalance(db, i))}</td><td>{stateBadge(invState(db, i))}</td></tr>)}</Table>}
    </>
  );
}

/* People the firm knows through a client: for a company, its directors, secretary and contact persons. They can be picked when generating
   or filing a document so everything about that person stays together under the company. */
function Contacts({ c }) {
  const { user, act } = useStore(); const [edit, setEdit] = useState(null); const w = can(user, 'clients.write'); const corp = c.type === 'Corporate';
  const fields = (p) => <><div className="row"><Field label="Name" name="name" id="c-name" defaultValue={p?.name} /><Field label="Role" name="role" id="c-role" defaultValue={p?.role || (corp ? 'Director' : 'Contact')} /></div><div className="row"><Field label="Email" name="email" id="c-email" type="email" defaultValue={p?.email} /><Field label="Phone" name="phone" id="c-phone" type="tel" defaultValue={p?.phone} /></div></>;
  const body = (d) => { if (!d.name?.trim()) throw Object.assign(new Error('v'), { fields: { name: 'Enter a name.' } }); return { name: d.name.trim(), role: d.role, email: d.email, phone: d.phone }; };
  return (
    <>
      <div className="list">{(c.contacts || []).map((p, i) => <div className="item" key={i}><div><span className="t">{p.name}</span> <span className="muted">{p.role}</span><div className="muted small">{[p.email, p.phone].filter(Boolean).join(' · ')}</div></div>
        {w && <span style={{ whiteSpace: 'nowrap' }}><button className="btn ghost sm" onClick={() => setEdit({ p, i })}>Edit</button> <button className="btn ghost sm" onClick={() => attempt(async () => { await act.deleteContact(c.id, i); toast('Removed.'); })}>Remove</button></span>}</div>)}{!(c.contacts || []).length && <div className="muted">None recorded.</div>}</div>
      {w && <Form reset onSubmit={async (d) => { await act.addContact(c.id, body(d)); toast('Added.'); }}>{fields()}<div><button className="btn sm" type="submit">Add person</button></div></Form>}
      {edit && <Modal title={`Edit ${edit.p.name}`} onClose={() => setEdit(null)}><Form onSubmit={async (d) => { await act.editContact(c.id, edit.i, body(d)); setEdit(null); toast('Saved.'); }}>{fields(edit.p)}<button className="btn" type="submit">Save</button></Form></Modal>}
    </>
  );
}

function ClientDocs({ c, ids }) {
  const { db, user } = useStore(); const [gen, setGen] = useState(false); const [up, setUp] = useState(false);
  const docs = db.documents.filter((d) => d.clientId === c.id || ids.has(d.matterId)).sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  return (
    <>
      {can(user, 'docs.upload') && <div className="toolbar"><button className="btn sm" onClick={() => setUp(true)}>Add a document</button><button className="btn sm" onClick={() => setGen(true)}>Generate a document</button></div>}
      <DocTable docs={docs} showMatter empty="No documents for this client yet." />
      {gen && <GenerateDoc clientId={c.id} onClose={() => setGen(false)} />}
      {up && <Modal title={`Add a document for ${c.name}`} onClose={() => setUp(false)}><ClientUpload clientId={c.id} onDone={() => setUp(false)} /></Modal>}
    </>
  );
}
