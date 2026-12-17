import { Field, Form, Note, PageHead, Panel, Logo, KV, toast } from '../components/ui.jsx';
import { PasswordPair } from '../components/password.jsx';
import { useStore } from '../store.jsx';
import { navigate } from '../lib/router.jsx';
import { STAFF_ROLE_LABELS } from '../data/constants.js';
import { FIRM } from '../data/firm.js';

const mismatch = (f) => { if (f.newPassword !== f.confirm) throw Object.assign(new Error('v'), { fields: { confirm: 'The two passwords do not match.' } }); };

/* Staff sign-in. This page is not linked from anywhere on the public website; staff open its address directly.
   Nothing here tells a visitor whether an email exists: the server answers every failure the same way. */
export function StaffLogin() {
  const { act } = useStore();
  return (
    <section className="section"><div className="wrap" style={{ maxWidth: 460 }}>
      <div className="form-card">
        <div style={{ textAlign: 'center', marginBottom: 12 }}><Logo size="nav" /></div>
        <h1 style={{ fontSize: '1.5rem' }}>Staff sign-in</h1>
        <p className="muted small">For {FIRM.name} personnel only. Accounts are created by the Super Admin. Clients do not have accounts: please contact the firm by email, telephone or WhatsApp.</p>
        <Form onSubmit={async (d) => {
          const errs = {}; if (!d.email?.trim()) errs.email = 'Enter your work email.'; if (!d.password) errs.password = 'Enter your password.';
          if (Object.keys(errs).length) throw Object.assign(new Error('v'), { fields: errs });
          const u = await act.login(d.email.trim(), d.password); navigate(u.mustChangePassword ? '/portal/account' : '/portal');
        }}>
          <Field label="Work email" name="email" type="email" autoComplete="username" required />
          <Field label="Password" name="password" type="password" autoComplete="current-password" required />
          <button className="btn" type="submit">Sign in</button>
        </Form>
        <p className="muted small" style={{ marginTop: 14 }}>Forgotten your password? Ask the Super Admin to reset it. Too many wrong attempts lock the account for 15 minutes.</p>
      </div>
    </div></section>
  );
}

/* Signed-in staff manage their own details and password. Also shown full-screen when a temporary password must be replaced.
   The job title is free text, belongs to the person, and carries no power: what someone can do never depends on it. */
export function Account() {
  const { user, act } = useStore(); const forced = user.mustChangePassword;
  return (
    <>
      <PageHead title={forced ? 'Choose a new password' : 'My account'} sub={forced ? 'Your password was set or reset by the Super Admin. Choose your own before continuing.' : 'Your details, job title and password.'} />
      {forced && <Note kind="bad" role="alert">You cannot use the system until you choose a new password.</Note>}
      <div className="grid g2" style={{ alignItems: 'start' }}>
        {!forced && <Panel title="My details"><KV rows={[['Name', user.name], ['Email', user.email]]} />
          <Form onSubmit={async (d) => { await act.updateProfile({ title: d.title, phone: d.phone }); toast('Details saved.'); }}>
            <Field label="My job title" name="title" id="me-title" defaultValue={user.title} hint="Write it however you like, for example “Senior Associate”. Your title is shown to colleagues in the directory and on cases you work on." />
            <Field label="Phone" name="phone" id="me-phone" type="tel" defaultValue={user.phone} />
            <div><button className="btn sm" type="submit">Save details</button></div>
          </Form></Panel>}
        <Panel title="Change password"><Form reset onSubmit={async (d) => {
          if (!d.currentPassword) throw Object.assign(new Error('v'), { fields: { currentPassword: 'Enter your current password.' } }); mismatch(d);
          await act.changePassword(d.currentPassword, d.newPassword); toast('Password changed.'); navigate('/portal');
        }}>
          <Field label="Current password" name="currentPassword" type="password" autoComplete="current-password" required />
          <PasswordPair prefix="me" label="New password" person={user.email.split('@')[0]} />
          <button className="btn" type="submit">Change password</button>
        </Form></Panel>
      </div>
    </>
  );
}

/* Super Admin only: create a staff account. The server rejects everyone else, whatever this page shows. */
export function StaffNew() {
  const { act } = useStore();
  return (
    <>
      <PageHead title="Create staff account" sub="Only the Super Admin can create accounts. The new person signs in with these details and must choose their own password at first sign-in." />
      <Panel title="New staff member"><Form onSubmit={async (d) => {
        mismatch(d); let u; try { u = await act.createStaff({ name: d.name, email: d.email, role: d.role, title: d.title, phone: d.phone, password: d.newPassword }); } catch (e) { if (e.fields?.password) e.fields = { ...e.fields, newPassword: e.fields.password }; throw e; }
        toast(`Account created for ${u.name}. Give them the temporary password in person or by phone.`); navigate('/portal/team');
      }}>
        <div className="row"><Field label="Full name" name="name" required autoComplete="off" /><Field label="Work email (their sign-in name)" name="email" type="email" required autoComplete="off" /></div>
        <div className="row"><Field label="Access" name="role" options={Object.entries(STAFF_ROLE_LABELS).map(([k, l]) => [k, l])} defaultValue="staff" hint="Everyone except the Super Admin has the same access as a staff member." /><Field label="Job title (they can change it later)" name="title" placeholder="e.g. Senior Associate" /></div>
        <Field label="Phone" name="phone" type="tel" autoComplete="off" />
        <PasswordPair prefix="ns" label="Temporary password" />
        <div><button className="btn" type="submit">Create account</button></div>
      </Form></Panel>
    </>
  );
}
