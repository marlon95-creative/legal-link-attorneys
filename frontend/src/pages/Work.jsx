import { useEffect, useState } from 'react';
import { Link, navigate } from '../lib/router.jsx';
import { Field, Form, Modal, PageHead, Panel, Pill, Search, Select, Table, Stages, attempt, toast } from '../components/ui.jsx';
import { MatterLink, dlPill, matterOf, staffOptions, userName, visibleMatters } from '../components/shared.jsx';
import { DocTable } from '../components/docs.jsx';
import { EventForm, MessageForm, TaskForm, TaskTable, Thread } from '../components/work.jsx';
import { useStore } from '../store.jsx';
import { can, canSeeMatter, isAdmin } from '../lib/roles.js';
import { DeleteBtn } from '../components/confirm.jsx';
import { GenerateDoc } from '../components/generate.jsx';
import { ClientUpload } from '../components/docs.jsx';
import { DOC_FLOW, LEAD_STAGES } from '../data/constants.js';
import { daysFromToday, fmtDate, fmtDateTime, isoDate, norm, todayISO } from '../lib/utils.js';

export function Leads() {
  const { db, user, act } = useStore(); const [q, setQ] = useState(''); const [st, setSt] = useState(''); const admin = isAdmin(user);
  const list = db.leads.filter((l) => (!q || norm(l.name + l.service + l.ref).includes(norm(q))) && (!st || l.stage === st)).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  const owner = (l) => (l.assignedTo ? userName(db, l.assignedTo) : null);
  return (
    <>
      <PageHead title="Leads and enquiries" sub="New requests from the website. A request stays private (only its reference, service and date show) until a staff member takes it or the Super Admin assigns it." />
      <div className="panel"><div className="body"><div className="stages">{LEAD_STAGES.map((s) => <span className="stage" key={s}>{s} · {db.leads.filter((l) => l.stage === s).length}</span>)}</div><div className="toolbar"><Search value={q} onChange={setQ} /><Select label="Stage" value={st} onChange={setSt} options={LEAD_STAGES} /></div></div></div>
      <Table heads={['Reference', 'Contact', 'Request', 'Preferred', 'Handled by', 'Stage', '']} empty="No enquiries match.">
        {list.map((l) => <tr key={l.id}><td className="mono">{l.ref}<div className="muted small">{l.kind}</div><div className="muted small">{fmtDate(l.createdAt)}</div></td>
          <td>{l.restricted ? <span className="muted small">Private until taken</span> : <><strong>{l.name}</strong><div className="muted small">{l.email}{l.phone && <><br />{l.phone}</>}</div></>}</td>
          <td>{l.service || '—'}{!l.restricted && <div className="muted small" style={{ maxWidth: '36ch' }}>{l.description}</div>}</td>
          <td className="small">{l.restricted ? '—' : <>{l.lawyer}<br />{l.prefDate ? `${fmtDate(l.prefDate)} ${l.prefTime}` : '—'}</>}</td>
          <td className="small">{owner(l) ? <>{owner(l)}{l.assignedTo === user.id && <> <Pill kind="info">You</Pill></>}</> : <Pill kind="warn">Unassigned</Pill>}</td>
          <td><Pill kind={l.stage === 'Enquiry' ? 'warn' : l.stage === 'Matter Creation' ? 'ok' : 'info'}>{l.stage}</Pill></td>
          <td style={{ whiteSpace: 'nowrap' }}>
            {!l.assignedTo && <button className="btn sm" onClick={() => attempt(async () => { await act.claimLead(l.id); toast('This enquiry is now yours. The contact details are visible to you.'); })}>Take enquiry</button>}
            {admin && <select value={l.assignedTo || ''} aria-label={`Assign ${l.ref}`} onChange={(e) => e.target.value && attempt(async () => { await act.assignLead(l.id, e.target.value); toast('Enquiry assigned.'); })}><option value="">{l.assignedTo ? 'Reassign…' : 'Assign to…'}</option>{staffOptions(db).map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>}
            {!l.restricted && l.assignedTo && <>{l.stage !== 'Enquiry' && l.stage !== 'Matter Creation' && <button className="btn ghost sm" onClick={() => attempt(() => act.moveLead(l.id, 'back'))}>Back</button>} {l.stage === 'Engagement' ? <Link className="btn sm" to={`/portal/matters/new?lead=${l.id}`}>Open case</Link> : l.stage === 'Matter Creation' ? (l.matterId && <Link to={`/portal/matters/${l.matterId}`}>View matter</Link>) : <button className="btn sm" onClick={() => attempt(async () => { await act.moveLead(l.id); toast('Moved to the next stage.'); })}>Next stage</button>}</>}
            <DeleteBtn what={`enquiry ${l.ref}`} onDelete={() => act.deleteLead(l.id)} /></td></tr>)}
      </Table>
    </>
  );
}

export function Documents() {
  const { db, user } = useStore(); const [q, setQ] = useState(''); const [st, setSt] = useState(''); const [cid, setCid] = useState(''); const [gen, setGen] = useState(false); const [up, setUp] = useState(false);
  const docs = db.documents.filter((d) => (!q || norm(d.name + d.folder + (d.person || '')).includes(norm(q))) && (!st || d.status === st) && (!cid || d.clientId === cid || matterOf(db, d.matterId)?.clientId === cid)).sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  return (
    <>
      <PageHead title="Documents" sub="Letters, opinions, case papers and generated documents for your clients. Add or remove documents, or generate one from a template."><button className="btn" onClick={() => setUp(true)}>Add a document</button><button className="btn" onClick={() => setGen(true)}>Generate a document</button></PageHead>
      <div className="panel"><div className="body"><div className="toolbar"><Search value={q} onChange={setQ} /><Select label="Client" value={cid} onChange={setCid} options={db.clients.map((c) => [c.id, c.name])} /><Select label="Status" value={st} onChange={setSt} options={DOC_FLOW} /></div>
        <div className="stages">{DOC_FLOW.map((x) => <span className="stage" key={x}>{x} · {docs.filter((d) => d.status === x).length}</span>)}</div></div></div>
      <DocTable docs={docs} showMatter empty="No documents match." />
      {gen && <GenerateDoc onClose={() => setGen(false)} />}
      {up && <Modal title="Add a document" onClose={() => setUp(false)}><ClientUpload onDone={() => setUp(false)} /></Modal>}
    </>
  );
}

export function Calendar() {
  const { db, user } = useStore(); const [base, setBase] = useState(todayISO().slice(0, 7)); const ms = visibleMatters(db, user); const [sel, setMid] = useState(''); const mid = sel || ms[0]?.id || '';
  const evs = db.events.filter((e) => canSeeMatter(user, matterOf(db, e.matterId))); const dls = db.deadlines.filter((d) => d.status === 'Open' && canSeeMatter(user, matterOf(db, d.matterId)));
  const [y, mo] = base.split('-').map(Number); const first = new Date(y, mo - 1, 1); const start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7));
  const cells = Array.from({ length: 42 }, (_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return { d, iso: isoDate(d), out: d.getMonth() !== mo - 1 }; });
  const shift = (n) => setBase(n === 0 ? todayISO().slice(0, 7) : isoDate(new Date(y, mo - 1 + n, 1)).slice(0, 7));
  return (
    <>
      <PageHead title="Calendar and Court Events" sub="Hearings, mentions, appointments and (in red) legal deadlines." />
      <Panel title={first.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })} actions={<><button className="btn ghost sm" onClick={() => shift(-1)}>Previous</button><button className="btn ghost sm" onClick={() => shift(0)}>Today</button><button className="btn ghost sm" onClick={() => shift(1)}>Next</button></>}>
        <div style={{ overflowX: 'auto' }}><div className="cal" role="grid" aria-label="Month calendar">{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => <div className="dow" role="columnheader" key={d}>{d}</div>)}
          {cells.map((c) => <div key={c.iso} role="gridcell" className={'day' + (c.out ? ' out' : '') + (c.iso === todayISO() ? ' today' : '')}><span className="tnum">{c.d.getDate()}</span>
            {evs.filter((e) => e.date === c.iso).map((e) => <Link key={e.id} className="chip" to={`/portal/matters/${e.matterId}?tab=hearings`} title={`${e.kind} ${e.time}: ${matterOf(db, e.matterId).title}`}>{e.time} {e.kind}</Link>)}
            {dls.filter((x) => x.due === c.iso).map((x) => <Link key={x.id} className="chip dl" to="/portal/deadlines" title={x.title}>Due: {x.title}</Link>)}</div>)}</div></div>
      </Panel>
      <Panel title="Agenda"><Table heads={['When', 'Event', 'Matter', 'Court / location', 'Advocate']} empty="Nothing scheduled.">{evs.filter((e) => e.date >= todayISO()).sort((a, b) => (a.date + a.time).localeCompare(b.date + b.time)).map((e) => <tr key={e.id}><td className="tnum">{fmtDate(e.date)} {e.time}{daysFromToday(e.date) === 0 && <><br /><Pill kind="warn">Today</Pill></>}</td><td><Pill kind={e.kind === 'Appointment' ? '' : 'info'}>{e.kind}</Pill></td><td><MatterLink m={matterOf(db, e.matterId)} tab="hearings" /></td><td className="small">{e.court || e.location}</td><td className="small">{userName(db, e.advocate)}</td></tr>)}</Table></Panel>
      <Panel title="Add event">{ms.length ? <><div className="field" style={{ maxWidth: 420 }}><label htmlFor="ev-m">Matter</label><select id="ev-m" value={mid} onChange={(e) => setMid(e.target.value)}>{ms.map((m) => <option key={m.id} value={m.id}>{m.title}</option>)}</select></div><EventForm key={mid} matterId={mid} /></> : <div className="empty">No matters available.</div>}</Panel>
    </>
  );
}

export function Deadlines() {
  const { db, user, act } = useStore(); const ms = visibleMatters(db, user);
  const list = db.deadlines.filter((d) => canSeeMatter(user, matterOf(db, d.matterId))).sort((a, b) => (a.status === 'Done') - (b.status === 'Done') || a.due.localeCompare(b.due));
  return (
    <>
      <PageHead title="Legal Deadlines" sub="Statutory and procedural due dates, kept apart from ordinary appointments." />
      <Table heads={['Deadline', 'Matter', 'Responsible', 'Due', '']} empty="No deadlines.">{list.map((d) => <tr key={d.id}><td><strong>{d.title}</strong><div className="muted small">{d.desc}</div></td><td><MatterLink m={matterOf(db, d.matterId)} /></td><td className="small">{userName(db, d.owner)}</td><td>{dlPill(d)}</td><td>{d.status === 'Open' ? <button className="btn sm" onClick={() => attempt(() => act.setDeadline(d.id, { status: 'Done' }))}>Mark done</button> : <button className="btn ghost sm" onClick={() => attempt(() => act.setDeadline(d.id, { status: 'Open' }))}>Reopen</button>} <DeleteBtn what="this deadline" onDelete={() => act.deleteDeadline(d.id)} /></td></tr>)}</Table>
      <Panel title="Add legal deadline"><Form reset onSubmit={async (d) => { await act.addDeadline(d); toast('Deadline added.'); }}><div className="row"><Field label="Description" name="title" required /><Field label="Matter" name="matterId" options={ms.map((m) => [m.id, m.title])} /><Field label="Due date" name="due" type="date" required /><Field label="Responsible" name="owner" options={staffOptions(db)} defaultValue={user.id} /></div><Field label="Notes" name="desc" /><div><button className="btn sm" type="submit">Add deadline</button></div></Form></Panel>
    </>
  );
}

export function Tasks() {
  const { db, user } = useStore(); const [q, setQ] = useState(''); const [st, setSt] = useState(''); const [who, setWho] = useState('');
  const ts = db.tasks.filter((t) => canSeeMatter(user, matterOf(db, t.matterId)) && (!q || norm(t.title).includes(norm(q))) && (!st || t.status === st) && (!who || (who === 'me' ? t.assignee === user.id : t.assignee === who))).sort((a, b) => (a.status === 'Done') - (b.status === 'Done') || (a.due || '9').localeCompare(b.due || '9'));
  return (
    <>
      <PageHead title="Tasks" sub="Assignments across your matters." />
      <div className="panel"><div className="body"><div className="toolbar"><Search value={q} onChange={setQ} /><Select label="Status" value={st} onChange={setSt} options={['Open', 'In Progress', 'Done']} /><Select label="Assignee" value={who} onChange={setWho} options={[['me', 'Me'], ...staffOptions(db)]} /></div></div></div>
      <TaskTable tasks={ts} showMatter empty="No tasks match." />
      <Panel title="Add task"><TaskForm /></Panel>
    </>
  );
}

export function Communications() {
  const { db, user, act } = useStore(); const ms = visibleMatters(db, user); const [sel, setMid] = useState(''); const mid = sel || ms[0]?.id || ''; const [q, setQ] = useState('');
  const msgs = db.messages.filter((g) => g.matterId === mid).sort((a, b) => a.at.localeCompare(b.at)); const all = db.messages.filter((g) => canSeeMatter(user, matterOf(db, g.matterId)));
  useEffect(() => { if (mid) act.markRead(mid).catch(() => {}); }, [mid, db.messages]); // eslint-disable-line
  return (
    <>
      <PageHead title="Communications" sub="Matter-specific team notes and records of client communication." />
      <div className="panel"><div className="body"><div className="toolbar"><label htmlFor="cm-sel" className="sr-only">Matter</label><select id="cm-sel" value={mid} onChange={(e) => setMid(e.target.value)} style={{ maxWidth: 420 }}>{ms.map((m) => <option key={m.id} value={m.id}>{m.title}{db.messages.some((g) => g.matterId === m.id && !g.readBy.includes(user.id)) ? ' (unread)' : ''}</option>)}</select></div></div></div>
      {mid && <><Thread msgs={msgs} /><MessageForm key={mid} matterId={mid} /></>}
      <Panel title="Search all correspondence"><div className="toolbar"><Search value={q} onChange={setQ} /></div>
        {q ? <Table heads={['When', 'Matter', 'From', 'Message']} empty="No messages match.">{all.filter((g) => norm(g.body + userName(db, g.authorId)).includes(norm(q))).map((g) => <tr key={g.id}><td className="small">{fmtDateTime(g.at)}</td><td><MatterLink m={matterOf(db, g.matterId)} /></td><td>{userName(db, g.authorId)}</td><td>{g.body}</td></tr>)}</Table> : <p className="muted small">Type to search messages across your matters.</p>}</Panel>
    </>
  );
}
