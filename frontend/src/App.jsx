import { useEffect } from 'react';
import { StoreProvider, useStore } from './store.jsx';
import { matchRoute, navigate, useRoute } from './lib/router.jsx';
import { useTheme } from './lib/theme.js';
import { PortalLayout, PublicLayout } from './components/Layout.jsx';
import { Note, Toasts } from './components/ui.jsx';
import { can } from './lib/roles.js';
import { dashboard } from './lib/dashboard.js';
import * as Pub from './pages/Public.jsx';
import Dashboard from './pages/Dashboard.jsx';
import { ClientDetail, Clients } from './pages/Clients.jsx';
import { MatterWorkspace, Matters, MortgageList, NewCase } from './pages/Matters.jsx';
import { Calendar, Communications, Deadlines, Documents, Leads, Tasks } from './pages/Work.jsx';
import Feed from './pages/Feed.jsx';
import LawyersAdmin from './pages/LawyersAdmin.jsx';
import Tracker from './pages/Tracker.jsx';
import { Billing } from './pages/Billing.jsx';
import { Reports, Settings, Team } from './pages/Admin.jsx';
import { Account, StaffLogin, StaffNew } from './pages/Staff.jsx';
import { STAFF_PATH } from './lib/config.js';

const pub = (c, title) => ({ c, kind: 'public', title });
const staff = (c, perm, title) => ({ c, kind: 'staff', perm, title });
/* There is deliberately no public route for signing in and no "register" route at all. The staff sign-in lives at
   STAFF_PATH, is not linked anywhere, and accounts are only created by the Super Admin inside the portal. */
const ROUTES = [
  ['/', pub(Pub.Home, 'Home')], ['/about', pub(Pub.About, 'About')], ['/practice-areas', pub(Pub.PracticeAreas, 'Practice Areas')], ['/lawyers', pub(Pub.Lawyers, 'Our Advocates')], ['/contact', pub(Pub.Contact, 'Contact')], ['/consultation', pub(Pub.Consultation, 'Request Consultation')],
  [STAFF_PATH, { c: StaffLogin, kind: 'login', title: 'Staff sign-in' }],
  ['/portal', staff(Dashboard, 'matters.read', 'Dashboard')], ['/portal/dashboard', staff(Dashboard, 'matters.read', 'Dashboard')], ['/portal/account', staff(Account, null, 'My account')], ['/portal/tracker', staff(Tracker, 'matters.read', 'Case tracker')], ['/portal/feed', staff(Feed, 'feed.rw', 'Firm feed')], ['/portal/lawyers', staff(LawyersAdmin, 'lawyers.manage', 'Lawyers and advocates')],
  ['/portal/leads', staff(Leads, 'leads.read', 'Leads')], ['/portal/clients', staff(Clients, 'clients.read', 'Clients')], ['/portal/clients/:id', staff(ClientDetail, 'clients.read', 'Client')],
  ['/portal/matters', staff(Matters, 'matters.read', 'Matters')], ['/portal/matters/new', staff(NewCase, 'case.open', 'Open New Case')], ['/portal/matters/:id', staff(MatterWorkspace, 'matters.read', 'Matter')], ['/portal/mortgage', staff(MortgageList, 'docs.read', 'Mortgage')],
  ['/portal/documents', staff(Documents, 'docs.read', 'Documents')], ['/portal/calendar', staff(Calendar, 'work.rw', 'Calendar')], ['/portal/deadlines', staff(Deadlines, 'work.rw', 'Deadlines')], ['/portal/tasks', staff(Tasks, 'work.rw', 'Tasks')], ['/portal/communications', staff(Communications, 'comms.rw', 'Communications')],
  ['/portal/billing', staff(Billing, 'billing.read', 'Billing')], ['/portal/team', staff(Team, 'team.read', 'Team')], ['/portal/team/new', staff(StaffNew, 'team.manage', 'Create staff account')], ['/portal/reports', staff(Reports, 'reports.read', 'Reports')], ['/portal/settings', staff(Settings, 'audit.read', 'Settings and audit log')],
].map(([path, r]) => ({ path, ...r }));

function setRobots(on) {
  let m = document.querySelector('meta[name="robots"]'); if (!m) { m = document.createElement('meta'); m.name = 'robots'; document.head.appendChild(m); }
  m.content = on ? 'noindex, nofollow' : 'index, follow';
}
const Wait = () => <div className="wrap section" role="status" aria-live="polite">Loading…</div>;

function Shell() {
  const { path, query } = useRoute(); const { db, user, ready, loading } = useStore(); const [theme, toggleTheme] = useTheme();
  const hit = matchRoute(ROUTES, path); const r = hit?.route; const kind = r?.kind;
  useEffect(() => { document.title = (r?.title ? r.title + ' | ' : '') + 'Legal Link Attorneys'; setRobots(kind === 'staff' || kind === 'login'); }, [r, kind]);
  /* Visitors who are not signed in are sent to the home page from any portal address: the portal does not reveal where staff sign in. */
  const bounce = ready && kind === 'staff' && !user; const already = ready && kind === 'login' && user;
  useEffect(() => { if (bounce) navigate('/'); else if (already) navigate(user.mustChangePassword ? '/portal/account' : '/portal'); }, [bounce, already, user]);
  useEffect(() => { if (ready && user?.mustChangePassword && kind === 'staff' && path !== '/portal/account') navigate('/portal/account'); }, [ready, user, kind, path]);
  if (!r) return <PublicLayout path={path} theme={theme} toggleTheme={toggleTheme}><Pub.NotFound /></PublicLayout>;
  if (kind === 'public' || kind === 'login') {
    if (kind === 'login' && (!ready || user)) return <PublicLayout path={path} theme={theme} toggleTheme={toggleTheme}><Wait /></PublicLayout>;
    const Page = r.c; return <PublicLayout path={path} theme={theme} toggleTheme={toggleTheme}><Page params={hit.params} query={query} /></PublicLayout>;
  }
  if (!ready || bounce) return <PublicLayout path={path} theme={theme} toggleTheme={toggleTheme}><Wait /></PublicLayout>;
  const Page = r.c; const forced = user.mustChangePassword; const denied = !forced && r.perm && !can(user, r.perm);
  let counts = {}; if (!forced && !loading) { const d = dashboard(db, user); counts = { '/portal/leads': d.newEnquiries.length, '/portal/feed': db.notices.filter((n) => !n.readBy.includes(user.id)).length, '/portal/communications': d.unread.length, '/portal/tasks': d.overdueTasks.length, '/portal/documents': d.docsReview.length }; }
  return (
    <PortalLayout path={path} theme={theme} toggleTheme={toggleTheme} counts={counts}>
      {denied ? <Note kind="bad" role="alert"><strong>Access denied.</strong> This area is not available to you.</Note> : forced && path !== '/portal/account' ? <Wait /> : loading ? <Wait /> : <Page params={hit.params} query={query} />}
    </PortalLayout>
  );
}
export default function App() { return <StoreProvider><Shell /><Toasts /></StoreProvider>; }
