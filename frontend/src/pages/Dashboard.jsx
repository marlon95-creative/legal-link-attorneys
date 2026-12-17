import { Link } from '../lib/router.jsx';
import { Kpi, PageHead, Panel, Empty, Pill } from '../components/ui.jsx';
import { dlPill, matterOf } from '../components/shared.jsx';
import { CaseTracker } from '../components/tracker.jsx';
import { useStore } from '../store.jsx';
import { dashboard } from '../lib/dashboard.js';
import { can, isAdmin } from '../lib/roles.js';
import { daysFromToday, fmtDate, fmtDateTime, num } from '../lib/utils.js';

/* Same dashboard for staff and the Super Admin. The top is "my work" (only cases I am on); below it, every registered case in brief via the
   tracker, plus the latest firm updates. Enquiry text and private notes never appear here. */
export default function Dashboard() {
  const { db, user } = useStore(); const d = dashboard(db, user); const urgent = [...d.overdueDeadlines, ...d.deadlines48]; const admin = isAdmin(user);
  const feed = db.notices.slice(0, 4); const unreadFeed = db.notices.filter((n) => !n.readBy.includes(user.id)).length;
  const max = Math.max(1, ...d.workload.map((x) => x.open));
  return (
    <>
      <PageHead title="Dashboard" sub={`Signed in as ${user.name}. The top shows your own work; the case tracker below shows every registered case in brief.`}><Link className="btn" to="/portal/matters/new">Open New Case</Link></PageHead>
      <div className="kpis">
        <Kpi to="/portal/calendar" value={d.hearingsToday.length} label="My hearings today" /><Kpi to="/portal/deadlines" urgent value={d.deadlines48.length} label="Deadlines within 48 hours" /><Kpi to="/portal/tasks" urgent value={d.overdueTasks.length} label="My overdue tasks" />
        <Kpi to="/portal/documents" value={d.docsReview.length} label="Documents in review" /><Kpi to="/portal/leads" value={d.newEnquiries.length} label="New enquiries" /><Kpi to="/portal/billing" value={num(d.outstanding)} label="Outstanding fees (TZS)" />
        <Kpi to="/portal/matters" value={d.active.length} label="My active matters" /><Kpi to="/portal/feed" urgent value={unreadFeed} label="Unread firm updates" /><Kpi to="/portal/communications" value={d.unread.length} label="Unread case messages" />
      </div>
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <Panel title="Firm updates" actions={<Link className="btn ghost sm" to="/portal/feed">Open feed</Link>}>
          {feed.length ? <div className="list">{feed.map((n) => <div className="item" key={n.id}><div><div className="small">{n.body}</div><div className="muted small">{n.kind === 'system' ? 'Update' : n.authorName} · {fmtDateTime(n.at)}</div></div>{!n.readBy.includes(user.id) && <Pill kind="ok">New</Pill>}</div>)}</div> : <Empty>Nothing yet.</Empty>}</Panel>
        <Panel title="My upcoming court events" actions={<Link className="btn ghost sm" to="/portal/calendar">Calendar</Link>}>
          {d.upcoming.length ? <div className="list">{d.upcoming.map((e) => { const n = daysFromToday(e.date); return <div className="item" key={e.id}><div><div className="t">{e.kind}: {matterOf(db, e.matterId)?.title}</div><div className="muted small">{e.court || e.location} {e.caseNo && '· ' + e.caseNo}</div></div><div style={{ textAlign: 'right' }}>{n === 0 ? <Pill kind="warn">Today</Pill> : n === 1 ? <Pill kind="info">Tomorrow</Pill> : null}<div className="small tnum">{fmtDate(e.date)} {e.time}</div></div></div>; })}</div> : <Empty>No upcoming events.</Empty>}</Panel>
        <Panel title="My urgent legal deadlines" actions={<Link className="btn ghost sm" to="/portal/deadlines">All deadlines</Link>}>
          {urgent.length ? <div className="list">{urgent.map((x) => <div className="item" key={x.id}><div><div className="t">{x.title}</div><div className="muted small">{matterOf(db, x.matterId)?.title}</div></div>{dlPill(x)}</div>)}</div> : <Empty>No urgent deadlines.</Empty>}</Panel>
        {admin && d.pendingApproval.length > 0 && <Panel title="Cases awaiting conflict approval"><div className="list">{d.pendingApproval.map((m) => <div className="item" key={m.id}><div><Link to={`/portal/matters/${m.id}`}>{m.title}</Link></div><Link className="btn sm" to={`/portal/matters/${m.id}`}>Review</Link></div>)}</div></Panel>}
        <Panel title="Team workload"><div className="grid">{d.workload.filter((w) => w.open || w.matters).map((w) => <div className="bar-row" key={w.u.id}><span>{w.u.name}</span><div className="bar-track" role="img" aria-label={`${w.open} open tasks`}><div className="bar-fill" style={{ width: (w.open / max) * 100 + '%' }} /></div><span className="tnum small" style={{ whiteSpace: 'nowrap' }}>{w.open} tasks · {w.matters} matters</span></div>)}{!d.workload.some((w) => w.open || w.matters) && <Empty>No open work yet.</Empty>}</div></Panel>
      </div>
      <Panel title="All registered cases in brief" actions={<Link className="btn ghost sm" to="/portal/tracker">Full tracker</Link>}>
        <CaseTracker limit={6} filters={false} />
      </Panel>
    </>
  );
}
