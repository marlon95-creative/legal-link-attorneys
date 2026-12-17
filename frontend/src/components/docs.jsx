import { useEffect, useState } from 'react';
import { Field, Form, Modal, Pill, Table, toast, attempt } from './ui.jsx';
import { MatterLink, clientName, matterOf, userName } from './shared.jsx';
import { Link } from '../lib/router.jsx';
import { useStore } from '../store.jsx';
import { can } from '../lib/roles.js';
import { DOC_FLOW, DOC_FOLDERS } from '../data/constants.js';
import { fmtDate, fmtDateTime, fmtSize } from '../lib/utils.js';
import { documentUrl } from '../lib/api.js';

export const FINAL = ['Approved', 'Signed', 'Filed'];
/* Previews are fetched with the staff session and shown from a local blob, so no file is ever served inline by the API. */
const PREVIEW_TYPES = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', txt: 'text/plain' };
export function DocPreview({ doc, onClose }) {
  const v = doc.versions[doc.versions.length - 1]; const [view, setView] = useState({ state: 'idle' }); const { db } = useStore();
  const ext = (v.filename.split('.').pop() || '').toLowerCase(); const mime = PREVIEW_TYPES[ext];
  useEffect(() => {
    if (!mime) return undefined; let url; let alive = true; setView({ state: 'loading' });
    fetch(documentUrl(doc.id, v.v), { credentials: 'include', headers: { 'X-Requested-With': 'LLA-WEB' } }).then((r) => { if (!r.ok) throw new Error('x'); return r.blob(); })
      .then(async (blob) => { if (!alive) return; if (mime === 'text/plain') setView({ state: 'text', text: (await blob.text()).slice(0, 4000) }); else { url = URL.createObjectURL(new Blob([blob], { type: mime })); setView({ state: 'image', url }); } })
      .catch(() => alive && setView({ state: 'error' }));
    return () => { alive = false; if (url) URL.revokeObjectURL(url); };
  }, [doc.id, v.v, mime]);
  return (
    <Modal title={doc.name} onClose={onClose}>
      {view.state === 'image' ? <img src={view.url} alt={v.filename} style={{ maxHeight: 340, objectFit: 'contain', background: 'var(--surface)' }} />
        : view.state === 'text' ? <pre style={{ whiteSpace: 'pre-wrap', maxHeight: 280, overflow: 'auto', background: 'var(--surface)', padding: 10 }}>{view.text}</pre>
        : <p className="muted small">{view.state === 'loading' ? 'Loading preview…' : view.state === 'error' ? 'The preview could not be loaded. Use Download instead.' : 'Preview is not available for this file type. Use Download to open it.'}</p>}
      <dl className="kv"><div><dt>Status</dt><dd>{doc.status}</dd></div><div><dt>Current version</dt><dd>v{doc.versions.length}</dd></div></dl>
      <h4>Version history</h4>
      <div className="list">{doc.versions.slice().reverse().map((x) => <div className="item" key={x.v}><span>v{x.v}: {x.filename} ({fmtSize(x.size)})<div className="muted small">{userName(db, x.by)} · {fmtDateTime(x.at)}{x.note && ' · ' + x.note}</div></span><a className="btn ghost sm" href={documentUrl(doc.id, x.v)} download={x.filename}>Download</a></div>)}</div>
    </Modal>
  );
}

export function DocActions({ d, onPreview }) {
  const { user, act } = useStore(); const i = DOC_FLOW.indexOf(d.status); const [del, setDel] = useState(false);
  const pick = (e) => { const f = e.target.files[0]; e.target.value = ''; if (!f) return; attempt(async () => { await act.uploadDoc({ replaceId: d.id, file: f }); toast('New version saved. Status reset to Draft.'); }); };
  return (
    <span style={{ display: 'inline-flex', gap: 4, flexWrap: 'wrap' }}>
      <button className="btn ghost sm" onClick={() => onPreview(d)}>Preview</button>
      {can(user, 'docs.review') && <>
        {i > 0 && <button className="btn ghost sm" onClick={() => attempt(() => act.advanceDoc(d.id, 'back'))}>Return</button>}
        {i < DOC_FLOW.length - 1 && <button className="btn sm" onClick={() => attempt(async () => { await act.advanceDoc(d.id); toast(`Moved to ${DOC_FLOW[i + 1]}.`); })}>→ {DOC_FLOW[i + 1]}</button>}
        <label className="btn ghost sm" style={{ cursor: 'pointer' }}>New version<input type="file" hidden onChange={pick} /></label></>}
      {can(user, 'docs.delete') && (del ? <><button className="btn danger sm" onClick={() => attempt(async () => { await act.deleteDoc(d.id); toast('Document deleted.'); })}>Confirm delete</button><button className="btn ghost sm" onClick={() => setDel(false)}>Cancel</button></> : <button className="btn ghost sm" onClick={() => setDel(true)}>Delete</button>)}
    </span>
  );
}

export function DocTable({ docs, showMatter, empty }) {
  const { db } = useStore(); const [pv, setPv] = useState(null);
  return (
    <>
      <Table heads={['Document', 'Status', 'Uploaded', 'Actions']} empty={empty || 'No documents yet.'}>
        {docs.map((d) => { const v = d.versions[d.versions.length - 1]; return (
          <tr key={d.id}><td><strong>{d.name}</strong>{d.generated && <> <Pill kind="info">Generated</Pill></>}<div className="muted small">{d.folder || d.category} · v{d.versions.length} · {v.filename} ({fmtSize(v.size)})</div>{showMatter && <div className="small">{d.matterId ? <MatterLink m={matterOf(db, d.matterId)} /> : <Link to={`/portal/clients/${d.clientId}`}>{clientName(db, d.clientId)}</Link>}{d.person && <span className="muted"> · {d.person}</span>}</div>}</td>
            <td><Pill kind={FINAL.includes(d.status) ? 'ok' : d.status === 'Draft' ? '' : 'warn'}>{d.status}</Pill></td>
            <td className="small">{userName(db, v.by)}<br />{fmtDate(v.at)}{d.reviewer && <><br />Reviewer: {userName(db, d.reviewer)}</>}</td><td><DocActions d={d} onPreview={setPv} /></td></tr>); })}
      </Table>
      {pv && <DocPreview doc={db.documents.find((x) => x.id === pv.id) || pv} onClose={() => setPv(null)} />}
    </>
  );
}

/* One file-picker form used for the matter documents tab and for each mortgage folder */
export function UploadForm({ matterId, folder, folders, compact }) {
  const { act } = useStore(); const [name, setName] = useState('');
  const submit = (e) => { e.preventDefault(); const f = e.currentTarget; const file = f.elements.file.files[0]; if (!file) { toast('Choose a file to upload.', true); return; } attempt(async () => { await act.uploadDoc({ matterId, folder: folder || f.elements.folder.value, name: f.elements.name?.value, file }); toast('Document uploaded as a draft.'); f.reset(); setName(''); }); };
  const fid = 'up-' + matterId + (folder || '').replace(/\W/g, '');
  return (
    <form onSubmit={submit} className={compact ? '' : 'row'} style={compact ? { gridTemplateColumns: '1fr auto', alignItems: 'end', gap: 8 } : undefined}>
      {!compact && !folder && <div className="field"><label htmlFor={fid + 'f'}>Folder / category</label><select id={fid + 'f'} name="folder">{folders.map((x) => <option key={x}>{x}</option>)}</select></div>}
      {!compact && <div className="field"><label htmlFor={fid + 'n'}>Document name</label><input id={fid + 'n'} name="name" type="text" value={name} onChange={(e) => setName(e.target.value)} /></div>}
      <div className="field"><label htmlFor={fid} className={compact ? 'sr-only' : ''}>{compact ? `File for ${folder}` : 'File'}</label><input id={fid} name="file" type="file" /></div>
      <div style={{ alignSelf: 'end' }}><button className="btn sm" type="submit">Upload</button></div>
    </form>
  );
}

/* Add a document to a client (a letter, an opinion, a case paper) without needing a case. For a company client the document can be filed under
   one of the people the firm knows through that company. A case can be chosen too, and then the document also appears in the case tracker. */
export function ClientUpload({ clientId: fixed, onDone }) {
  const { db, act } = useStore(); const [cid, setCid] = useState(fixed || db.clients[0]?.id || ''); const client = db.clients.find((c) => c.id === cid);
  const ms = db.matters.filter((m) => m.clientId === cid);
  return (
    <Form onSubmit={async (d, f) => {
      const file = f.elements.file.files[0]; if (!file) throw Object.assign(new Error('v'), { fields: { file: 'Choose a file to add.' } }); if (!cid) throw Object.assign(new Error('v'), { fields: { clientId: 'Choose a client.' } });
      await act.uploadDoc({ file, clientId: d.matterId ? undefined : cid, matterId: d.matterId || undefined, folder: d.folder, person: d.person || undefined, name: d.name || undefined }); toast('Document added.'); onDone?.();
    }}>
      {!fixed && <Field label="Client" name="clientId" id="cu-client" defaultValue={cid} onChange={(e) => setCid(e.target.value)} options={db.clients.map((c) => [c.id, `${c.name} (${c.type})`])} />}
      <div className="row"><Field label="Type of document" name="folder" id="cu-folder" options={DOC_FOLDERS} /><Field label="Name (optional)" name="name" id="cu-name" /></div>
      <div className="row"><Field label="Belongs to a case (optional)" name="matterId" id="cu-matter" options={[['', 'No case: client file'], ...ms.map((m) => [m.id, m.title])]} />
        {client?.type === 'Corporate' && <Field label="Person at the company (optional)" name="person" id="cu-person" options={[['', 'The company itself'], ...(client.contacts || []).map((p) => [p.name, `${p.name}${p.role ? ' · ' + p.role : ''}`])]} />}</div>
      <Field label="File" name="file" id="cu-file" type="file" />
      <div><button className="btn" type="submit">Add document</button></div>
    </Form>
  );
}
