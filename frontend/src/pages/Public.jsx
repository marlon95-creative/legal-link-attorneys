import { useEffect, useState } from 'react';
import { Link } from '../lib/router.jsx';
import { Field, Form } from '../components/ui.jsx';
import { useStore } from '../store.jsx';
import { initials, todayISO } from '../lib/utils.js';
import { LEAD_STAGES, PRACTICE_AREAS } from '../data/constants.js';
import { FIRM } from '../data/firm.js';
import { API_BASE } from '../lib/config.js';

const Hero = ({ eyebrow, title, lead, children }) => (
  <section className="hero"><div className="wrap"><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{lead && <p className="lead">{lead}</p>}{children && <div className="hero-actions">{children}</div>}</div></section>
);
const Head = ({ eyebrow, title, children }) => <div className="section-head">{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h2>{title}</h2>{children}</div>;

export function Home() {
  return (
    <>
      <Hero eyebrow="Notaries Public & Commissioner for Oaths" title="Clear legal counsel, from first consultation to final registration." lead="Legal Link Attorneys advises individuals, families and companies on mortgages, property, disputes and commercial agreements, and keeps every matter organised from the first call to the last filing.">
        <Link className="btn" to="/consultation">Request a consultation</Link><Link className="btn on-brand" to="/practice-areas">See our services</Link>
      </Hero>
      <section className="section"><div className="wrap">
        <Head eyebrow="Practice areas" title="Where we can help"><p className="muted">Each area is handled by an advocate who stays with your matter until it closes.</p></Head>
        <div className="grid g3">{PRACTICE_AREAS.slice(0, 6).map(([n, d]) => <article className="tile" key={n}><h3>{n}</h3><p className="muted">{d}</p></article>)}</div>
        <p style={{ marginTop: 20 }}><Link to="/practice-areas">All practice areas</Link></p>
      </div></section>
      <section className="section alt"><div className="wrap grid g2" style={{ alignItems: 'start' }}>
        <div><Head eyebrow="Mortgage and conveyancing" title="Every form in its place" /><p className="muted" style={{ maxWidth: '60ch' }}>Mortgage work involves many documents. We keep Form 99, Form 29, Form 30, Form 54 and Form 40 in separate, labelled folders, alongside the debenture, specific debenture and any variations, so nothing is mistaken for something else.</p></div>
        <div className="tile"><h3>Typical mortgage file</h3><ul className="muted" style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 4 }}>{['Mortgage issues and particulars', 'Forms 99, 29, 30, 54 and 40', 'Debenture, specific debenture and variations', 'Title documents and searches', 'Consents and approvals', 'Valuation and due diligence', 'Execution and registration'].map((x) => <li key={x}>{x}</li>)}</ul></div>
      </div></section>
      <section className="section"><div className="wrap">
        <Head eyebrow="How an enquiry becomes a matter" title="What happens after you contact us" />
        <div className="stages" role="list">{LEAD_STAGES.map((s, i) => <span key={s} role="listitem" className={'stage' + (i === 0 ? ' cur' : '')}>{s}</span>)}</div>
        <p className="muted" style={{ marginTop: 14, maxWidth: '70ch' }}>We check for conflicts of interest before anything else, then confirm the service you need, meet with you, and send a written proposal. Your matter opens only once you have engaged us.</p>
      </div></section>
      <section className="section alt"><div className="wrap grid g2" style={{ alignItems: 'center' }}><div><h2>Ready to talk to an advocate?</h2><p className="muted" style={{ marginTop: 8 }}>Tell us what you need and when you are free. Please keep confidential details for the consultation itself.</p></div><div><Link className="btn" to="/consultation">Request a consultation</Link></div></div></section>
    </>
  );
}

export const About = () => (
  <>
    <Hero eyebrow="About the firm" title={FIRM.name} lead="A law firm built around clear communication, careful records and steady follow-through." />
    <section className="section"><div className="wrap grid g2" style={{ alignItems: 'start' }}>
      <div className="section-head"><h2>Who we are</h2>
        <p>{FIRM.name} was incorporated in Tanzania on {FIRM.incorporated} under {FIRM.incorporatedUnder}. The company took over, as a going concern, the business carried on under the name {FIRM.continuesBusiness}. {FIRM.licence}</p>
        <p className="muted">We provide legal services and company secretarial services for individuals, families, local and foreign companies and organisations, and we are Notaries Public and Commissioner for Oaths.</p></div>
      <div className="grid">{[['Clear next steps', 'You always know what we are waiting for and what we are doing.'], ['Careful records', 'Documents are versioned and reviewed before they are treated as final.'], ['Privacy by default', 'Only the people working on your matter can see it.']].map(([t, d]) => <div className="tile" key={t}><h3>{t}</h3><p className="muted">{d}</p></div>)}</div>
    </div></section>
    <section className="section alt"><div className="wrap">
      <Head eyebrow="What we do" title="Services of the firm" />
      <ul className="muted" style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 6, maxWidth: '80ch' }}>{FIRM.objects.map((x) => <li key={x}>{x}</li>)}</ul>
      <p style={{ marginTop: 18 }}><Link to="/practice-areas">See our practice areas</Link></p>
    </div></section>
    <section className="section"><div className="wrap">
      <Head eyebrow="Registered office" title="Where to find us" />
      <p className="muted">{FIRM.address.join(', ')}.<br />{FIRM.postal}.</p>
    </div></section>
  </>
);

export const PracticeAreas = () => (
  <>
    <Hero eyebrow="Services" title="Practice areas" lead="The matters we take on, and what is usually involved." />
    <section className="section"><div className="wrap grid g2">{PRACTICE_AREAS.map(([n, d]) => <article className="tile" key={n}><h3>{n}</h3><p className="muted">{d}</p><Link to={`/consultation?service=${encodeURIComponent(n)}`}>Request a consultation about this</Link></article>)}</div></section>
  </>
);

/* The public list comes straight from the firm's records, managed by the Super Admin, so additions, edits, photos and removals show here
   without a new release. It refreshes every 30 seconds and whenever the visitor returns to the tab. */
export function usePublicLawyers() {
  const [list, setList] = useState(null);
  useEffect(() => {
    let live = true;
    const load = () => fetch(API_BASE + '/public/lawyers', { headers: { Accept: 'application/json' } }).then((r) => (r.ok ? r.json() : Promise.reject())).then((d) => { if (live) setList(Array.isArray(d) ? d : []); }).catch(() => { if (live) setList((x) => x || []); });
    load(); const id = setInterval(load, 30000); const vis = () => { if (!document.hidden) load(); }; document.addEventListener('visibilitychange', vis);
    return () => { live = false; clearInterval(id); document.removeEventListener('visibilitychange', vis); };
  }, []);
  return list;
}

export function Lawyers() {
  const list = usePublicLawyers();
  return (
    <>
      <Hero eyebrow="Our team" title="Our lawyers and advocates" lead="The people who will handle your matter, and how to reach them." />
      <section className="section"><div className="wrap">
        {list === null && <p className="muted" role="status">Loading…</p>}
        {list && !list.length && <p className="muted">Our team list is being updated. Please <Link to="/contact">contact the firm</Link> and we will connect you with an advocate.</p>}
        <div className="grid g2">{(list || []).map((u) => (
          <article className="tile" key={u.id}><div className="person">{u.photo ? <img className="lw-photo" src={u.photo} alt={`Photo of ${u.name}`} width="72" height="72" loading="lazy" /> : <div className="avatar" aria-hidden="true">{initials(u.name)}</div>}
            <div><h3 style={{ border: 0, padding: 0 }}>{u.name}</h3><div className="muted small">{[u.kind, u.position].filter(Boolean).join(' · ')}{u.rollNo && ` · Roll No. ${u.rollNo}`}</div></div></div>
            {u.qualifications && <p className="small">{u.qualifications}</p>}
            {u.bio && <p style={{ whiteSpace: 'pre-wrap' }}>{u.bio}</p>}
            {u.specialisations?.length > 0 && <p className="small"><strong>Areas of practice:</strong> {u.specialisations.join(', ')}</p>}
            {u.languages?.length > 0 && <p className="small"><strong>Languages:</strong> {u.languages.join(', ')}</p>}
            {(u.email || u.phone || u.whatsapp) && <p className="small">{u.email && <a href={'mailto:' + u.email}>{u.email}</a>}{u.phone && <>{u.email && ' · '}<a href={'tel:' + u.phone.replace(/[^+\d]/g, '')}>{u.phone}</a></>}</p>}
            <Link to={`/consultation?lawyer=${encodeURIComponent(u.name)}`}>Request a consultation with {u.name.split(' ')[0]}</Link></article>))}</div>
      </div></section>
    </>
  );
}

function EnquiryForm({ kind, query }) {
  const { act } = useStore(); const [ref, setRef] = useState(null); const lawyers = usePublicLawyers() || [];
  if (ref) return <div className="form-card" role="status"><h2>{kind === 'Consultation' ? 'Request received' : 'Message received'}</h2><p>Your reference is <strong className="mono">{ref}</strong>. Your request has been sent to the firm's professional email.{kind === 'Consultation' && ' We run a conflict-of-interest check first, then contact you to confirm the appointment.'}</p><div><Link className="btn" to="/">Back to home</Link></div></div>;
  const c = kind === 'Consultation';
  return (
    <Form className="form-card" onSubmit={async (d) => setRef(await act.submitEnquiry(kind, d))}>
      <input className="hp" type="text" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" />
      <div className="row"><Field label="Full name" name="name" required /><Field label="Email" name="email" type="email" required /></div>
      <div className="row"><Field label="Phone" name="phone" type="tel" required={c} hint={c ? 'We use this to confirm your appointment.' : undefined} />
        {c ? <Field label="Practice area" name="service" required defaultValue={query.get('service') || ''} options={[['', 'Choose…'], ...PRACTICE_AREAS.map(([n]) => n)]} /> : <Field label="Topic" name="service" options={[['', 'General enquiry'], ...PRACTICE_AREAS.map(([n]) => n)]} />}</div>
      {c && <div className="row"><Field label="Preferred lawyer" name="lawyer" defaultValue={query.get('lawyer') || 'No preference'} options={['No preference', ...lawyers.map((u) => u.name)]} /><Field label="Preferred date" name="prefDate" type="date" min={todayISO()} /><Field label="Preferred time" name="prefTime" type="time" /></div>}
      <Field label={c ? 'Briefly describe your issue' : 'Message'} name="description" type="textarea" required hint="Please do not include account numbers, ID numbers or other sensitive details." />
      <div><button className="btn" type="submit">{c ? 'Send request' : 'Send message'}</button></div>
    </Form>
  );
}
export const Consultation = ({ query }) => (<><Hero eyebrow="Consultation" title="Request a consultation" lead="Tell us what you need and when you are free. An advocate will confirm a time with you." /><section className="section"><div className="wrap" style={{ maxWidth: 820 }}><EnquiryForm kind="Consultation" query={query} /></div></section></>);
export const Contact = ({ query }) => (
  <><Hero eyebrow="Contact" title="Contact the firm" lead="Send a service request below, or reach us directly by email, telephone or WhatsApp." />
    <section className="section"><div className="wrap grid g2" style={{ alignItems: 'start' }}><EnquiryForm kind="Contact" query={query} /><ContactCard /></div></section></>
);
export function ContactCard() {
  return (
    <div className="tile"><h3>Reach us directly</h3>
      <ul className="contact-list">
        <li><strong>Email</strong><br /><a href={'mailto:' + FIRM.email}>{FIRM.email}</a></li>
        {FIRM.phone && <li><strong>Telephone</strong><br /><a href={FIRM.phoneHref}>{FIRM.phone}</a></li>}
        {FIRM.whatsapp && <li><strong>WhatsApp</strong><br /><a href={FIRM.whatsappHref} target="_blank" rel="noopener noreferrer">Message us on WhatsApp</a></li>}
        <li><strong>Office</strong><br />{FIRM.address.map((l) => <span key={l}>{l}<br /></span>)}{FIRM.postal}</li>
      </ul>
      <p className="muted small">Clients do not need an account. The service request form goes straight to the firm's professional email.</p>
    </div>
  );
}
export const NotFound = () => <Hero eyebrow="Not found" title="That page does not exist"><Link className="btn" to="/">Back to home</Link></Hero>;
