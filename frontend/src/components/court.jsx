import { useState } from 'react';
import { Empty, Field, Form, Panel, Table, attempt, toast } from './ui.jsx';
import { DeleteBtn } from './confirm.jsx';
import { staffOptions, userName } from './shared.jsx';
import { useStore } from '../store.jsx';
import { fmtDate, todayISO } from '../lib/utils.js';

/* The court side of a case, in the same order the tracker shows it: judges, court orders, the court's decision, proceedings. */
export function CourtTab({ m }) {
  const { db, act } = useStore(); const orders = db.orders.filter((o) => o.matterId === m.id); const pro = db.proceedings.filter((p) => p.matterId === m.id); const d = m.decision || {};
  const [judges, setJudges] = useState(m.judges || []);
  const saveJudges = (list) => attempt(async () => { await act.setMatter(m.id, { judges: list.filter((j) => j.name.trim()) }); toast('Judges saved.'); });
  return (
    <div className="grid">
      <Panel title="Judges and magistrates">
        {judges.map((j, i) => <div className="row" key={i} style={{ alignItems: 'end' }}><Field label="Name" id={`j-n-${i}`} name={`jn${i}`} value={j.name} onChange={(e) => setJudges(judges.map((x, k) => k === i ? { ...x, name: e.target.value } : x))} /><Field label="Role" id={`j-r-${i}`} name={`jr${i}`} value={j.role} onChange={(e) => setJudges(judges.map((x, k) => k === i ? { ...x, role: e.target.value } : x))} placeholder="Judge, Magistrate, Registrar" /><div><button type="button" className="btn ghost sm" onClick={() => { const l = judges.filter((_, k) => k !== i); setJudges(l); saveJudges(l); }}>Remove</button></div></div>)}
        {!judges.length && <Empty>No judges recorded. Judges named on hearings are added automatically.</Empty>}
        <div className="toolbar"><button type="button" className="btn ghost sm" onClick={() => setJudges([...judges, { name: '', role: 'Judge' }])}>Add judge</button><button type="button" className="btn sm" onClick={() => saveJudges(judges)}>Save judges</button></div>
      </Panel>
      <Panel title="Court orders">
        <Table heads={['Date', 'Order', 'Issued by', 'Comply by', '']} empty="No court orders recorded.">{orders.map((o) => <tr key={o.id}><td className="tnum">{fmtDate(o.date)}</td><td><strong>{o.title}</strong><div className="muted small">{o.details}</div></td><td className="small">{o.issuedBy}</td><td className="tnum small">{o.due ? fmtDate(o.due) : '—'}</td><td><DeleteBtn what="this order" onDelete={() => act.deleteOrder(o.id)} /></td></tr>)}</Table>
        <Form reset onSubmit={async (f) => { await act.addOrder({ matterId: m.id, date: f.date, title: f.title, details: f.details, issuedBy: f.issuedBy, due: f.due || undefined }); toast('Court order recorded.'); }}>
          <div className="row"><Field label="Date of order" name="date" id="o-date" type="date" required defaultValue={todayISO()} /><Field label="Issued by" name="issuedBy" id="o-by" placeholder="Judge or court" /><Field label="Comply by (optional)" name="due" id="o-due" type="date" /></div>
          <Field label="Order" name="title" id="o-title" required /><Field label="Details" name="details" id="o-det" type="textarea" /><div><button className="btn sm" type="submit">Record court order</button></div>
        </Form>
      </Panel>
      <Panel title="Decision of the court">
        <Form key={JSON.stringify(d)} onSubmit={async (f) => { await act.setMatter(m.id, { decision: { outcome: f.outcome, text: f.text, date: f.date } }); toast('Decision saved.'); }}>
          <div className="row"><Field label="Outcome" name="outcome" id="d-out" defaultValue={d.outcome} placeholder="Judgment for client, dismissed, settled…" /><Field label="Date of decision" name="date" id="d-date" type="date" defaultValue={d.date} /></div>
          <Field label="Decision in brief" name="text" id="d-text" type="textarea" defaultValue={d.text} />
          <div className="toolbar"><button className="btn sm" type="submit">Save decision</button>{(d.outcome || d.text) && <button type="button" className="btn ghost sm" onClick={() => attempt(async () => { await act.setMatter(m.id, { decision: {} }); toast('Decision cleared.'); })}>Clear</button>}</div>
        </Form>
      </Panel>
      <Panel title="Case proceedings">
        <Table heads={['Date', 'Stage', 'What happened', 'Next', '']} empty="No proceedings recorded.">{pro.map((p) => <tr key={p.id}><td className="tnum">{fmtDate(p.date)}</td><td><strong>{p.stage}</strong></td><td className="small">{p.summary}<div className="muted">{userName(db, p.by)}</div></td><td className="small">{p.nextStep}{p.nextDate && <div className="tnum">{fmtDate(p.nextDate)}</div>}</td><td><DeleteBtn what="this entry" onDelete={() => act.deleteProceeding(p.id)} /></td></tr>)}</Table>
        <Form reset onSubmit={async (f) => { await act.addProceeding({ matterId: m.id, date: f.date, stage: f.stage, summary: f.summary, nextStep: f.nextStep, nextDate: f.nextDate || undefined }); toast('Proceeding recorded.'); }}>
          <div className="row"><Field label="Date" name="date" id="p-date" type="date" required defaultValue={todayISO()} /><Field label="Stage" name="stage" id="p-stage" required placeholder="Filing, Mention, Hearing, Judgment…" /></div>
          <Field label="What happened" name="summary" id="p-sum" type="textarea" required />
          <div className="row"><Field label="Next step" name="nextStep" id="p-next" /><Field label="Next date" name="nextDate" id="p-nd" type="date" /></div><div><button className="btn sm" type="submit">Record proceeding</button></div>
        </Form>
      </Panel>
    </div>
  );
}

/* Case team: anyone on the team can add colleagues so the work is shared. */
export function TeamEdit({ m }) {
  const { db, act } = useStore(); const staff = staffOptions(db).filter(([id]) => id !== m.lead);
  return (
    <Panel title="Case team">
      <p className="muted small">Colleagues ticked here can open the full workspace of this case. Everyone else still sees it in the read-only case tracker.</p>
      <div className="grid g2">{staff.map(([id, n]) => <label key={id} style={{ display: 'flex', gap: 8 }}><input type="checkbox" checked={m.team.includes(id)} onChange={(e) => attempt(async () => { await act.setMatter(m.id, { team: e.target.checked ? [...m.team, id] : m.team.filter((x) => x !== id) }); toast('Case team updated.'); })} /> {n}</label>)}</div>
    </Panel>
  );
}
