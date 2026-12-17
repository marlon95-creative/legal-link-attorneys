import { useState } from 'react';
import { Link } from '../lib/router.jsx';
import { Empty, Pill, Search, Select } from './ui.jsx';
import { statusPill, prioPill } from './shared.jsx';
import { useStore } from '../store.jsx';
import { MATTER_STATUSES } from '../data/constants.js';
import { fmtDate, money, norm } from '../lib/utils.js';

/* The case tracker. Every registered case is shown the same way, in the order the firm asked for:
   1 Parties, 2 Nature, 3 Lawyers and advocates, 4 Judges, 5 Billing and payments, 6 Documents, 7 Court orders, 8 Court decision, 9 Proceedings.
   It is a read-only glimpse so nobody needs to ask "where is that case?". It never carries document contents, private notes, client
   messages or enquiry text: the server only sends summaries. Only people on the case team (and the Super Admin) get the "Open" link. */
const Sec = ({ n, title, children }) => <section className="tk-sec"><h4><span className="tk-n">{n}</span>{title}</h4>{children}</section>;
const None = ({ children = 'None recorded' }) => <p className="muted small">{children}</p>;

export function CaseCard({ c, open }) {
  const b = c.billing; const d = c.decision || {};
  return (
    <details className="tk" open={open}>
      <summary>
        <span className="tk-title"><strong>{c.title}</strong><span className="muted small mono">{c.ref || (c.pending ? 'Awaiting approval' : '')}</span></span>
        <span className="tk-meta">{statusPill(c.status)} {prioPill(c.priority)}{c.nextHearing && <span className="small tnum">Next: {fmtDate(c.nextHearing.date)} {c.nextHearing.time}</span>}</span>
      </summary>
      <div className="tk-body">
        <Sec n="1" title="Case parties">{c.parties.length ? <ul className="tk-list">{c.parties.map((p, i) => <li key={i}><span className="muted">{p.role}</span> {p.name}</li>)}</ul> : <None />}</Sec>
        <Sec n="2" title="Nature of the case"><p><strong>{c.nature.type}</strong></p>{c.nature.court && <p className="small">{c.nature.court}{c.nature.externalNo && ` · ${c.nature.externalNo}`}</p>}{c.nature.summary && <p className="muted small">{c.nature.summary}</p>}</Sec>
        <Sec n="3" title="Lawyers and advocates involved">{c.lawyers.length ? <ul className="tk-list">{c.lawyers.map((l) => <li key={l.id}>{l.name}{l.lead && <Pill kind="info">Lead</Pill>}{l.title && <span className="muted small"> · {l.title}</span>}</li>)}</ul> : <None />}</Sec>
        <Sec n="4" title="Judges">{c.judges.length ? <ul className="tk-list">{c.judges.map((j, i) => <li key={i}>{j.name}{j.role && <span className="muted small"> · {j.role}</span>}</li>)}</ul> : <None />}</Sec>
        <Sec n="5" title="Billings and payments">{b.invoices.length || b.payments.length
          ? <><p className="tnum small">Billed <strong>{money(b.billed)}</strong> · Paid <strong>{money(b.paid)}</strong> · Balance <strong>{money(b.balance)}</strong></p><ul className="tk-list">{b.invoices.map((i) => <li key={i.no} className="small"><span className="mono">{i.no}</span> {money(i.total)} <Pill kind={i.status === 'Paid' ? 'ok' : ''}>{i.status}</Pill></li>)}{b.payments.map((p) => <li key={p.receiptNo} className="small"><span className="mono">{p.receiptNo}</span> received {money(p.amount)} on {fmtDate(p.date)}</li>)}</ul></>
          : <None>No billing yet</None>}</Sec>
        <Sec n="6" title="Documents and subsequent documents">{c.documents.length ? <ul className="tk-list">{c.documents.slice(0, 8).map((x) => <li key={x.id} className="small">{x.name} <span className="muted">· {x.folder} · v{x.versions}</span> <Pill kind={['Approved', 'Signed', 'Filed'].includes(x.status) ? 'ok' : ''}>{x.status}</Pill></li>)}{c.documents.length > 8 && <li className="muted small">+ {c.documents.length - 8} more</li>}</ul> : <None />}</Sec>
        <Sec n="7" title="Court orders">{c.orders.length ? <ul className="tk-list">{c.orders.map((o) => <li key={o.id} className="small"><span className="tnum">{fmtDate(o.date)}</span> {o.title}{o.due && <span className="muted"> · due {fmtDate(o.due)}</span>}</li>)}</ul> : <None />}</Sec>
        <Sec n="8" title="Decision of the court">{d.outcome || d.text ? <><p><strong>{d.outcome}</strong>{d.date && <span className="muted small"> · {fmtDate(d.date)}</span>}</p>{d.text && <p className="small">{d.text}</p>}</> : <None>No decision yet</None>}</Sec>
        <Sec n="9" title="Case proceedings">{c.proceedings.length ? <ol className="tk-list">{c.proceedings.map((x) => <li key={x.id} className="small"><span className="tnum">{fmtDate(x.date)}</span> <strong>{x.stage}</strong> {x.summary}{x.nextDate && <span className="muted"> · next {fmtDate(x.nextDate)}</span>}</li>)}</ol> : <None />}</Sec>
      </div>
      <footer className="tk-foot">{c.canOpen ? <Link className="btn sm" to={`/portal/matters/${c.id}`}>Open case workspace</Link> : <span className="muted small">You are not on this case team. This is a read-only summary.</span>}</footer>
    </details>
  );
}

export function CaseTracker({ limit, filters = true }) {
  const { db } = useStore(); const [q, setQ] = useState(''); const [st, setSt] = useState('');
  const all = db.tracker.filter((c) => (!q || norm(c.title + c.ref + c.parties.map((p) => p.name).join(' ') + c.lawyers.map((l) => l.name).join(' ')).includes(norm(q))) && (!st || c.status === st));
  const list = limit ? all.slice(0, limit) : all;
  return (
    <>
      {filters && <div className="toolbar" style={{ marginBottom: 12 }}><Search value={q} onChange={setQ} placeholder="Search cases, parties, lawyers" /><Select label="Status" value={st} onChange={setSt} options={MATTER_STATUSES} /></div>}
      {list.length ? <div className="tk-list-wrap">{list.map((c, i) => <CaseCard key={c.id} c={c} open={!!limit ? false : i === 0 && all.length < 4} />)}</div> : <Empty>No registered cases match.</Empty>}
      {limit && all.length > limit && <p className="small" style={{ marginTop: 10 }}><Link to="/portal/tracker">See all {all.length} cases</Link></p>}
    </>
  );
}
