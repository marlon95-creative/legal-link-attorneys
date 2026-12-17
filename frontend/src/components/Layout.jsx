import { useEffect, useState } from 'react';
import { Link } from '../lib/router.jsx';
import { Logo } from './ui.jsx';
import { useStore } from '../store.jsx';
import { can, isAdmin } from '../lib/roles.js';
import { PRACTICE_AREAS } from '../data/constants.js';
import { FIRM } from '../data/firm.js';

const PUBLIC_NAV = [['/', 'Home'], ['/about', 'About'], ['/practice-areas', 'Practice Areas'], ['/lawyers', 'Our Advocates'], ['/contact', 'Contact']];

function ThemeButton({ theme, toggle }) {
  const dark = theme === 'dark';
  return (
    <button className="btn on-brand theme-toggle" onClick={toggle} aria-label={`Switch to ${dark ? 'light' : 'dark'} mode`} title={`Switch to ${dark ? 'light' : 'dark'} mode`}>
      {dark
        ? <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
        : <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>}
    </button>
  );
}

export function PublicLayout({ path, theme, toggleTheme, children }) {
  const { user } = useStore(); const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);
  return (
    <>
      <a className="skip" href="#main-content" onClick={(e) => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>
      <header className="nav"><div className="wrap nav-in">
        <Logo />
        <nav className={'nav-links' + (open ? ' open' : '')} aria-label="Main">
          {PUBLIC_NAV.map(([p, t]) => <Link key={p} to={p} aria-current={path === p ? 'page' : undefined}>{t}</Link>)}
          <Link to="/consultation" aria-current={path === '/consultation' ? 'page' : undefined}>Request Consultation</Link>
        </nav>
        <div className="nav-actions"><ThemeButton theme={theme} toggle={toggleTheme} />{user && <Link to="/portal" className="btn on-brand sm">My portal</Link>}
          <button className="btn on-brand sm menu-btn pub" aria-expanded={open} onClick={() => setOpen(!open)}>Menu</button></div>
      </div></header>
      <main id="main-content" tabIndex={-1}>{children}</main>
      <footer className="footer"><div className="wrap">
        <div><Logo size="footer" /><p className="small" style={{ color: 'rgba(255,255,255,.8)', maxWidth: '34ch', marginTop: 12 }}>{FIRM.tagline}.</p></div>
        <div><h4>Firm</h4><ul>{PUBLIC_NAV.map(([p, t]) => <li key={p}><Link to={p}>{t}</Link></li>)}</ul></div>
        <div><h4>Services</h4><ul>{PRACTICE_AREAS.slice(0, 5).map(([n]) => <li key={n}><Link to="/practice-areas">{n}</Link></li>)}</ul></div>
        <div><h4>Contact</h4><ul><li><a href={'mailto:' + FIRM.email}>{FIRM.email}</a></li>{FIRM.phone && <li><a href={FIRM.phoneHref}>{FIRM.phone}</a></li>}{FIRM.whatsapp && <li><a href={FIRM.whatsappHref} target="_blank" rel="noopener noreferrer">WhatsApp</a></li>}<li>{FIRM.address[0]}, Dar es Salaam</li><li>{FIRM.postal}</li><li><Link to="/consultation">Request a consultation</Link></li></ul></div>
        <div className="legal">Information on this website is general and does not create a lawyer-client relationship. Please do not send confidential case details through the website forms.</div>
      </div></footer>
    </>
  );
}

const STAFF_NAV = [
  ['Overview', [['/portal/dashboard', 'Dashboard', 'matters.read'], ['/portal/tracker', 'Case tracker', 'matters.read'], ['/portal/feed', 'Firm feed', 'feed.rw'], ['/portal/leads', 'Leads and enquiries', 'leads.read']]],
  ['Legal work', [['/portal/clients', 'Clients', 'clients.read'], ['/portal/matters', 'Matters / Cases', 'matters.read'], ['/portal/mortgage', 'Mortgage / Conveyancing', 'docs.read'], ['/portal/documents', 'Documents', 'docs.read']]],
  ['Time and tasks', [['/portal/calendar', 'Calendar and Court Events', 'work.rw'], ['/portal/deadlines', 'Legal Deadlines', 'work.rw'], ['/portal/tasks', 'Tasks', 'work.rw'], ['/portal/communications', 'Communications', 'comms.rw']]],
  ['Firm', [['/portal/billing', 'Billing and Finance', 'billing.read'], ['/portal/team', 'STAFF', 'team.read'], ['/portal/lawyers', 'Lawyers and advocates', 'lawyers.manage'], ['/portal/reports', 'Reports and Analytics', 'reports.read'], ['/portal/settings', 'Settings and audit log', 'audit.read']]],
  ['Account', [['/portal/account', 'My account', null]]],
];

export function PortalLayout({ path, theme, toggleTheme, counts = {}, children }) {
  const { user, act } = useStore(); const [side, setSide] = useState(false);
  useEffect(() => setSide(false), [path]);
  const isActive = (p) => (path === p || (path.startsWith(p + '/') && p !== '/portal/dashboard'));
  return (
    <>
      <header className="nav"><div className="wrap nav-in">
        <Logo />
        <div className="nav-actions" style={{ marginLeft: 'auto' }}>
          <span className="small who" style={{ textAlign: 'right', lineHeight: 1.25, minWidth: 0 }}><strong style={{ display: 'block' }}>{user.name}</strong><span style={{ opacity: 0.8 }}>{isAdmin(user) ? 'Super Admin' : user.title || 'Staff'}</span></span>
          <ThemeButton theme={theme} toggle={toggleTheme} />
          <button className="btn on-brand sm" onClick={async () => { await act.logout(); location.hash = '#/'; }}>Log out</button>
          <button className="btn on-brand sm menu-btn" aria-expanded={side} onClick={() => setSide(!side)}>Menu</button>
        </div>
      </div></header>
      <div className="shell">
        <nav className={'side' + (side ? ' open' : '')} aria-label="Portal">
          {STAFF_NAV.map(([g, items]) => { const vis = items.filter(([, , perm]) => !perm || can(user, perm)); return vis.length ? <div key={g}><div className="grp">{g}</div>{vis.map(([p, t]) => <Link key={p} to={p} aria-current={isActive(p) ? 'page' : undefined}><span>{t === 'STAFF' ? (isAdmin(user) ? 'Staff management' : 'Staff directory') : t}</span>{counts[p] ? <span className="badge-n" aria-label={counts[p] + ' items'}>{counts[p]}</span> : null}</Link>)}</div> : null; })}
        </nav>
        <main id="main-content" className="main" tabIndex={-1}>{children}</main>
      </div>
    </>
  );
}
