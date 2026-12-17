import { useState } from 'react';
import { DeleteBtn } from '../components/confirm.jsx';
import { Field, Form, Kpi, Modal, PageHead, Panel, Pill, Table, Tabs, toast } from '../components/ui.jsx';
import { MatterLink, clientName, matterOf, stateBadge, visibleMatters } from '../components/shared.jsx';
import { useStore } from '../store.jsx';
import { can, canSeeMatter } from '../lib/roles.js';
import { invBalance, invPaid, invState, invTotal } from '../lib/finance.js';
import { addDays, fmtDate, money, num, todayISO } from '../lib/utils.js';

export function Billing({ query }) {
  const { db, user, act } = useStore(); const w = can(user, 'billing.write'); const [tab, setTab] = useState(query.get('matter') ? 'invoices' : 'invoices'); const [pay, setPay] = useState(null); const [stmt, setStmt] = useState(db.clients[0]?.id);
  const ms = visibleMatters(db, user); const ok = (x) => !x.matterId || canSeeMatter(user, matterOf(db, x.matterId));
  const inv = db.invoices.filter(ok); const live = inv.filter((i) => i.status !== 'Cancelled'); const billed = live.reduce((s, i) => s + invTotal(i), 0); const paid = live.reduce((s, i) => s + invPaid(db, i), 0);
  const pre = matterOf(db, query.get('matter'));
  const tabs = [['invoices', 'Invoices'], ['quotes', 'Fee proposals'], ['payments', 'Payments and receipts'], ['expenses', 'Expenses'], ['statements', 'Client statements']];
  const sInv = inv.filter((i) => i.clientId === stmt); const sPay = db.payments.filter((p) => p.clientId === stmt && ok(p));
  const rows = [...sInv.map((i) => ({ d: i.issued, n: i.no, c: invTotal(i), p: 0 })), ...sPay.map((p) => ({ d: p.date, n: p.receiptNo, c: 0, p: p.amount }))].sort((a, b) => a.d.localeCompare(b.d));
  return (
    <>
      <PageHead title="Billing and Finance" sub="Totals and balances are calculated from the transactions below." />
      <div className="kpis"><Kpi value={num(billed)} label="Billed (TZS)" /><Kpi value={num(paid)} label="Collected (TZS)" /><Kpi urgent value={num(billed - paid)} label="Outstanding (TZS)" /><Kpi urgent value={live.filter((i) => invState(db, i) === 'Overdue').length} label="Overdue invoices" /></div>
      <Tabs tabs={tabs} current={tab} onPick={setTab} />
      {tab === 'invoices' && <>
        <Table heads={['Invoice', 'Client / matter', 'Due', { t: 'Total', num: true }, { t: 'Paid', num: true }, { t: 'Balance', num: true }, 'State', '']} empty="No invoices.">
          {inv.map((i) => <tr key={i.id}><td className="mono">{i.no}</td><td>{clientName(db, i.clientId)}<div className="small"><MatterLink m={matterOf(db, i.matterId)} /></div></td><td>{fmtDate(i.due)}</td><td className="num">{num(invTotal(i))}</td><td className="num">{num(invPaid(db, i))}</td><td className="num">{num(invBalance(db, i))}</td><td>{stateBadge(invState(db, i))}</td><td>{w && invBalance(db, i) > 0 && <button className="btn sm" onClick={() => setPay(i)}>Record payment</button>} <DeleteBtn what={`invoice ${i.no}`} onDelete={(c) => act.deleteInvoice(i.id, c)} /></td></tr>)}</Table>
        {w && <Panel title="Create invoice"><Form reset onSubmit={async (d) => { const no = await act.createInvoice(d); toast(`Invoice ${no} created.`); }}>
          <div className="row"><Field label="Client" name="clientId" id="f-inv-client" defaultValue={pre?.clientId} options={db.clients.map((c) => [c.id, c.name])} /><Field label="Matter" name="matterId" id="f-inv-matter" defaultValue={pre?.id || ''} options={[['', 'Not linked'], ...ms.map((m) => [m.id, m.title])]} /><Field label="Due date" name="due" type="date" id="f-inv-due" defaultValue={addDays(30)} /></div>
          <div className="row"><Field label="Line description" name="desc" required id="f-inv-desc" /><Field label="Quantity" name="qty" type="number" defaultValue={1} min="0" step="0.25" id="f-inv-qty" /><Field label="Rate (TZS)" name="rate" type="number" min="0" id="f-inv-rate" /></div>
          <div><button className="btn sm" type="submit">Create invoice</button></div></Form></Panel>}</>}
      {tab === 'quotes' && <>
        <Table heads={['Quote', 'Client', 'Description', { t: 'Amount (TZS)', num: true }, 'Status']} empty="No fee proposals.">{db.quotes.filter((q) => !q.matterId || canSeeMatter(user, matterOf(db, q.matterId))).map((q) => <tr key={q.id}><td className="mono">{q.no}</td><td>{clientName(db, q.clientId)}</td><td>{q.desc}</td><td className="num">{num(q.amount)}</td><td><Pill kind={q.status === 'Accepted' ? 'ok' : 'info'}>{q.status}</Pill> <DeleteBtn what="this proposal" onDelete={() => act.deleteQuote(q.id)} /></td></tr>)}</Table>
        {w && <Panel title="New fee proposal"><Form reset onSubmit={async (d) => { await act.addQuote(d); toast('Fee proposal created.'); }}><div className="row"><Field label="Client" name="clientId" id="f-q-client" options={db.clients.map((c) => [c.id, c.name])} /><Field label="Matter" name="matterId" id="f-q-matter" options={[['', 'Not linked'], ...ms.map((m) => [m.id, m.title])]} /><Field label="Amount (TZS)" name="amount" type="number" id="f-q-amt" /></div><Field label="Description" name="desc" id="f-q-desc" /><div><button className="btn sm" type="submit">Create proposal</button></div></Form></Panel>}</>}
      {tab === 'payments' && <Table heads={['Receipt', 'Date', 'Client', 'Invoice', 'Method', { t: 'Amount (TZS)', num: true }, '']} empty="No payments.">{db.payments.filter(ok).sort((a, b) => b.date.localeCompare(a.date)).map((p) => <tr key={p.id}><td className="mono">{p.receiptNo}</td><td>{fmtDate(p.date)}</td><td>{clientName(db, p.clientId)}</td><td className="mono">{db.invoices.find((i) => i.id === p.invoiceId)?.no}</td><td>{p.method}</td><td className="num">{num(p.amount)}</td><td><DeleteBtn what={`receipt ${p.receiptNo}`} onDelete={() => act.deletePayment(p.id)} /></td></tr>)}</Table>}
      {tab === 'expenses' && <Table heads={['Date', 'Matter', 'Expense', 'Billable', { t: 'Amount (TZS)', num: true }, '']} empty="No expenses.">{db.expenses.filter(ok).map((e) => <tr key={e.id}><td>{fmtDate(e.date)}</td><td><MatterLink m={matterOf(db, e.matterId)} /></td><td>{e.desc}</td><td>{e.billable ? 'Yes' : 'No'}</td><td className="num">{num(e.amount)}</td><td><DeleteBtn what="this expense" onDelete={() => act.deleteExpense(e.id)} /></td></tr>)}</Table>}
      {tab === 'statements' && <><div className="field" style={{ maxWidth: 380 }}><label htmlFor="stmt-c">Client</label><select id="stmt-c" value={stmt} onChange={(e) => setStmt(e.target.value)}>{db.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></div>
        <Panel title={'Statement for ' + clientName(db, stmt)}><Table heads={['Date', 'Document', { t: 'Charges', num: true }, { t: 'Payments', num: true }]} empty="No activity.">{rows.map((r, i) => <tr key={i}><td>{fmtDate(r.d)}</td><td className="mono">{r.n}</td><td className="num">{r.c ? num(r.c) : ''}</td><td className="num">{r.p ? num(r.p) : ''}</td></tr>)}</Table><p className="tnum"><strong>Balance due:</strong> {money(sInv.reduce((s, i) => s + invBalance(db, i), 0))}</p></Panel></>}
      {pay && <Modal title="Record payment" onClose={() => setPay(null)}><p>{pay.no} · {clientName(db, pay.clientId)}<br />Balance: <strong>{money(invBalance(db, pay))}</strong></p>
        <Form onSubmit={async (d) => { const r = await act.recordPayment(pay, d); setPay(null); toast(`Receipt ${r} issued.`); }}><Field label="Amount (TZS)" name="amount" type="number" required defaultValue={invBalance(db, pay)} /><Field label="Method" name="method" options={['Bank transfer', 'Mobile money', 'Cash', 'Cheque']} /><Field label="Date" name="date" type="date" defaultValue={todayISO()} /><button className="btn" type="submit">Record payment</button></Form></Modal>}
    </>
  );
}
