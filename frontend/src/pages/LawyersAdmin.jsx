import { useRef, useState } from 'react';
import { Empty, Field, Form, Modal, Note, PageHead, Panel, Pill, attempt, toast } from '../components/ui.jsx';
import { DeleteBtn } from '../components/confirm.jsx';
import { useStore } from '../store.jsx';
import { FIRM } from '../data/firm.js';
import { LAWYER_KINDS, PRACTICE_AREAS } from '../data/constants.js';
import { initials } from '../lib/utils.js';

/* Super Admin: the firm's lawyers and advocates. Whatever is saved here is what visitors see on the public "Our advocates" page (it refreshes
   itself every half minute and whenever the page is reopened). A lawyer can be linked to a staff account so that consultation requests for that
   lawyer go to that person, and so that their direct contact is shown. */
export const Avatar = ({ l, size = 56 }) => l.photo ? <img className="lw-photo" src={l.photo} alt={`Photo of ${l.name}`} width={size} height={size} style={{ width: size, height: size }} /> : <div className="avatar" style={{ width: size, height: size }} aria-hidden="true">{initials(l.name)}</div>;

function LawyerForm({ l, onDone }) {
  const { db, act } = useStore(); const file = useRef(null); const [photo, setPhoto] = useState(null);
  const staff = db.users.filter((u) => u.active !== false);
  return (
    <Form onSubmit={async (d) => {
      const body = { name: d.name, kind: d.kind, position: d.position, rollNo: d.rollNo, qualifications: d.qualifications, bio: d.bio, specialisations: d.specialisations.split(',').map((x) => x.trim()).filter(Boolean),
        languages: d.languages, email: d.email, phone: d.phone, whatsapp: d.whatsapp, userId: d.userId || null, showContact: !!d.showContact, published: !!d.published };
      const saved = l ? await act.setLawyer(l.id, body) : await act.addLawyer(body);
      const f = file.current?.files?.[0]; if (f) await act.uploadLawyerPhoto(saved.id || l.id, f);
      toast(l ? 'Profile updated. The public page now shows the change.' : 'Added. The profile is on the public page if it is marked as published.'); onDone();
    }}>
      <div className="row"><Field label="Full name" name="name" id="lw-name" required defaultValue={l?.name} /><Field label="Type" name="kind" id="lw-kind" options={LAWYER_KINDS} defaultValue={l?.kind || 'Advocate'} /></div>
      <div className="row"><Field label="Position at the firm" name="position" id="lw-pos" defaultValue={l?.position} hint="For example: Managing Partner, Senior Associate." /><Field label="Roll number" name="rollNo" id="lw-roll" defaultValue={l?.rollNo} hint="Advocates' roll number on the practising certificate." /></div>
      <Field label="Qualifications and admission" name="qualifications" id="lw-qual" defaultValue={l?.qualifications} hint="For example: Advocate of the High Court of Tanzania." />
      <Field label="About (shown to visitors)" name="bio" id="lw-bio" type="textarea" rows={5} defaultValue={l?.bio} />
      <div className="row"><Field label="Areas of practice (comma separated)" name="specialisations" id="lw-spec" defaultValue={(l?.specialisations || []).join(', ')} hint={`For example: ${PRACTICE_AREAS.slice(0, 2).map((x) => x[0].split(' (')[0]).join(', ')}`} /><Field label="Languages (comma separated)" name="languages" id="lw-lang" defaultValue={(l?.languages || []).join(', ')} /></div>
      <div className="row"><Field label="Work email" name="email" id="lw-email" type="email" defaultValue={l?.email} /><Field label="Phone" name="phone" id="lw-phone" type="tel" defaultValue={l?.phone} /><Field label="WhatsApp number" name="whatsapp" id="lw-wa" type="tel" defaultValue={l?.whatsapp} /></div>
      <Field label="Linked staff account" name="userId" id="lw-user" defaultValue={l?.userId || ''} options={[['', 'Not linked'], ...staff.map((u) => [u.id, `${u.name} (${u.email})`])]} hint="Consultation requests for this lawyer are routed to the linked staff member, whose contact details are used if the fields above are empty." />
      <div className="field"><label htmlFor="lw-photo">Photo (JPG, PNG or WebP, up to 3 MB)</label><input id="lw-photo" ref={file} type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setPhoto(e.target.files[0] ? URL.createObjectURL(e.target.files[0]) : null)} />
        {(photo || l?.photo) && <img className="lw-photo" src={photo || l.photo} alt="Photo preview" style={{ width: 96, height: 96, marginTop: 8 }} />}</div>
      <label style={{ display: 'flex', gap: 8 }}><input type="checkbox" name="showContact" value="1" defaultChecked={l ? l.showContact : true} /> Show contact details on the public page</label>
      <label style={{ display: 'flex', gap: 8 }}><input type="checkbox" name="published" value="1" defaultChecked={l ? l.published : true} /> Published: visible to visitors on the website</label>
      <div><button className="btn" type="submit">{l ? 'Save changes' : 'Add to the firm'}</button></div>
    </Form>
  );
}

export default function LawyersAdmin() {
  const { db, act } = useStore(); const [edit, setEdit] = useState(null); const [adding, setAdding] = useState(false); const [busy, setBusy] = useState(false);
  const importProfile = () => attempt(async () => { setBusy(true); for (const a of FIRM.advocates) await act.addLawyer({ name: a.name, kind: 'Advocate', rollNo: a.roll, qualifications: a.role, published: true, showContact: true }); toast('The four advocates from the company profile were added. Complete their details and add photos.'); setBusy(false); });
  return (
    <>
      <PageHead title="Lawyers and advocates" sub="Everything here appears live on the public “Our advocates” page. Add new lawyers, edit their details, add photos, and remove those who have left.">
        <button className="btn" onClick={() => setAdding(true)}>Add lawyer or advocate</button></PageHead>
      <Note>The list below is the public list. Unpublished profiles stay here but are hidden from visitors. Removing a profile never deletes the person's staff account.</Note>
      {!db.lawyers.length && <Panel title="Nothing added yet"><p className="muted">The public page shows only the people you add here. The company profile names four advocates; you can add them in one step and then complete their profiles.</p><div><button className="btn" disabled={busy} onClick={importProfile}>Add the four advocates from the company profile</button></div></Panel>}
      <div className="grid g2">{db.lawyers.map((l) => (
        <article className="tile" key={l.id}>
          <div className="person"><Avatar l={l} size={72} /><div><h3 style={{ border: 0, padding: 0 }}>{l.name}</h3><div className="muted small">{l.kind}{l.position && ` · ${l.position}`}{l.rollNo && ` · Roll No. ${l.rollNo}`}</div>
            <div style={{ marginTop: 4 }}>{l.published ? <Pill kind="ok">On public page</Pill> : <Pill kind="warn">Hidden</Pill>} {l.userId ? <Pill kind="info">Linked to staff: {db.users.find((u) => u.id === l.userId)?.name || '—'}</Pill> : <Pill>No staff link</Pill>}</div></div></div>
          {l.bio ? <p className="small" style={{ whiteSpace: 'pre-wrap' }}>{l.bio.length > 220 ? l.bio.slice(0, 220) + '…' : l.bio}</p> : <p className="muted small">No biography yet.</p>}
          <p className="small muted">{[l.effective?.email, l.effective?.phone].filter(Boolean).join(' · ') || 'No contact details'}</p>
          <div className="toolbar"><button className="btn sm" onClick={() => setEdit(l)}>Edit</button>
            <button className="btn ghost sm" onClick={() => attempt(async () => { await act.setLawyer(l.id, { published: !l.published }); toast(l.published ? 'Hidden from the public page.' : 'Now on the public page.'); })}>{l.published ? 'Hide' : 'Publish'}</button>
            <DeleteBtn label="Remove" what={`${l.name}'s profile (they left the firm)`} onDelete={() => act.deleteLawyer(l.id)} /></div>
        </article>))}</div>
      {!db.lawyers.length ? null : null}
      {adding && <Modal title="Add lawyer or advocate" onClose={() => setAdding(false)}><LawyerForm onDone={() => setAdding(false)} /></Modal>}
      {edit && <Modal title={`Edit ${edit.name}`} onClose={() => setEdit(null)}><LawyerForm l={edit} onDone={() => setEdit(null)} /></Modal>}
    </>
  );
}
