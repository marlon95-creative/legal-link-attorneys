import { useState } from 'react';
import { Field, Form, Modal, Note, toast } from './ui.jsx';
import { useStore } from '../store.jsx';
import { documentUrl } from '../lib/api.js';

/* Document generator. The staff member picks a document type, the person it concerns (for a company client: a director, secretary or other
   individual the firm knows through the company), and fills the few fields the template asks for. Everything the system already knows about the
   client and the case is merged in automatically, and the result is stored with the client's other documents as a Draft for an advocate to check. */
export function GenerateDoc({ clientId: fixedClient, matterId, onClose }) {
  const { db, act } = useStore(); const [cid, setCid] = useState(fixedClient || (matterId && db.matters.find((m) => m.id === matterId)?.clientId) || db.clients[0]?.id || '');
  const client = db.clients.find((c) => c.id === cid); const corp = client?.type === 'Corporate';
  const templates = db.templates.filter((t) => !t.corporateOnly || corp); const [key, setKey] = useState(templates[0]?.key || '');
  const t = templates.find((x) => x.key === key) || templates[0]; const [done, setDone] = useState(null);
  const contacts = client?.contacts || [];
  if (done) return <Modal title="Document created" onClose={onClose}><Note kind="ok" role="status">“{done.name}” was generated and saved{done.person ? ` under ${done.person}` : ''} with the client's documents as a Draft.</Note>
    <p className="muted small">Placeholders marked “[to be completed]” still need information. Download it, complete it, then upload the finished version as a new version of the same document.</p>
    <div className="toolbar"><a className="btn" href={documentUrl(done.id, 1)} download>Download .docx</a><button className="btn ghost" onClick={onClose}>Close</button></div></Modal>;
  return (
    <Modal title="Generate a document" onClose={onClose}>
      <Form onSubmit={async (d) => {
        const fields = {}; (t?.fields || []).forEach((f) => { fields[f.name] = d['f_' + f.name]; });
        let r; try { r = await act.generateDoc({ template: t?.key, clientId: matterId ? undefined : cid, matterId, contactIndex: d.contactIndex === '' ? undefined : Number(d.contactIndex), fields }); }
        catch (e) { if (e.fields) e.fields = Object.fromEntries(Object.entries(e.fields).map(([k, v]) => [k.startsWith('fields.') ? 'f_' + k.slice(7) : k === 'template' ? 'template' : k, v])); throw e; }
        toast('Document generated and stored.'); setDone(r);
      }}>
        {!fixedClient && !matterId && <Field label="Client" name="clientId" id="g-client" defaultValue={cid} onChange={(e) => { setCid(e.target.value); setKey(''); }} options={db.clients.map((c) => [c.id, `${c.name} (${c.type})`])} />}
        <Field label="Document type" name="template" id="g-template" defaultValue={t?.key} onChange={(e) => setKey(e.target.value)} options={templates.map((x) => [x.key, x.title])} hint={t?.desc} />
        <Field label={corp ? 'Person at the company this concerns (optional)' : 'Related person (optional)'} name="contactIndex" id="g-contact" options={[['', 'No specific person'], ...contacts.map((p, i) => [String(i), `${p.name}${p.role ? ' · ' + p.role : ''}`])]} hint={corp && !contacts.length ? 'Add directors and contact persons on the client page and they will appear here.' : undefined} />
        {(t?.fields || []).map((f) => <Field key={t.key + f.name} label={f.label} name={'f_' + f.name} id={'g-' + f.name} type={f.type === 'textarea' ? 'textarea' : f.type === 'date' ? 'date' : 'text'} defaultValue={f.default} required={f.required} hint={f.hint} />)}
        <div><button className="btn" type="submit" disabled={!t}>Generate document</button></div>
      </Form>
    </Modal>
  );
}
