import { useEffect, useState } from 'react';
import { Link } from '../lib/router.jsx';
import { Empty, Field, Form, PageHead, Panel, Pill, attempt, toast } from '../components/ui.jsx';
import { DeleteBtn } from '../components/confirm.jsx';
import { userName } from '../components/shared.jsx';
import { useStore } from '../store.jsx';
import { isAdmin } from '../lib/roles.js';
import { fmtDateTime } from '../lib/utils.js';

/* The firm feed is how staff work in separate spaces yet never miss anything: announcements to everyone, direct messages between two people,
   and automatic one-line updates when work happens (a case opened, a hearing set, a payment received, a new enquiry arrives).
   The automatic lines never contain private text such as notes, document contents or what an enquirer wrote. */
export default function Feed() {
  const { db, user, act } = useStore(); const [mode, setMode] = useState('all'); const unread = db.notices.filter((n) => !n.readBy.includes(user.id));
  useEffect(() => { const t = setTimeout(() => { if (unread.length) act.markNoticesRead().catch(() => {}); }, 2500); return () => clearTimeout(t); }, [unread.length]); // eslint-disable-line
  const shown = db.notices.filter((n) => mode === 'all' || (mode === 'mine' && n.kind === 'direct') || (mode === 'ann' && n.kind === 'announcement') || (mode === 'sys' && n.kind === 'system'));
  const others = db.users.filter((x) => x.id !== user.id && x.active !== false);
  return (
    <>
      <PageHead title="Firm feed" sub="Announcements, direct messages and automatic updates, so nothing about the firm is missed.">{unread.length > 0 && <button className="btn ghost" onClick={() => attempt(() => act.markNoticesRead())}>Mark all read ({unread.length})</button>}</PageHead>
      <div className="grid g2" style={{ alignItems: 'start' }}>
        <div className="grid">
          <Panel title="Post a message">
            <Form reset onSubmit={async (d) => { if (!d.body?.trim()) throw Object.assign(new Error('v'), { fields: { body: 'Write a message first.' } }); await act.postNotice({ body: d.body.trim(), recipientId: d.recipientId || undefined }); toast(d.recipientId ? 'Message sent.' : 'Announcement posted for everyone.'); }}>
              <Field label="To" name="recipientId" id="fd-to" options={[['', 'Everyone at the firm (announcement)'], ...others.map((x) => [x.id, x.name + ' (private message)'])]} />
              <Field label="Message" name="body" id="fd-body" type="textarea" />
              <div><button className="btn" type="submit">Send</button></div>
            </Form>
          </Panel>
          <Panel title="My private notes"><PrivateNotes /></Panel>
        </div>
        <div>
          <div className="tabs" role="tablist">{[['all', 'All'], ['ann', 'Announcements'], ['mine', 'Direct messages'], ['sys', 'Updates']].map(([k, l]) => <button key={k} role="tab" aria-selected={mode === k} onClick={() => setMode(k)}>{l}</button>)}</div>
          {shown.length ? <div className="feed">{shown.map((n) => { const un = !n.readBy.includes(user.id); const mine = n.authorId === user.id;
            return <article key={n.id} className={'feed-item' + (un ? ' unread' : '') + ' ' + n.kind}>
              <header><strong>{n.kind === 'system' ? 'Firm update' : n.authorName || 'Staff'}</strong>
                {n.kind === 'direct' && <Pill kind="info">{mine ? `To ${userName(db, n.recipientId)}` : 'Private message to you'}</Pill>}{n.kind === 'announcement' && <Pill kind="warn">Announcement</Pill>}{un && <Pill kind="ok">New</Pill>}
                <span className="muted small">{fmtDateTime(n.at)}</span></header>
              <p>{n.body}</p>
              {n.matterId && <p className="small"><Link to={`/portal/tracker`}>{n.matterTitle || 'Case'}{n.matterRef && ` · ${n.matterRef}`}</Link></p>}
              {(mine || isAdmin(user)) && n.kind !== 'system' && <div><DeleteBtn what="this message" onDelete={() => act.deleteNotice(n.id)} /></div>}
              {isAdmin(user) && n.kind === 'system' && <div><DeleteBtn what="this update" onDelete={() => act.deleteNotice(n.id)} /></div>}
            </article>; })}</div> : <Empty>Nothing here yet.</Empty>}
        </div>
      </div>
    </>
  );
}

/* Notes only their owner can read. Not even the Super Admin sees them. */
function PrivateNotes() {
  const { db, act } = useStore(); const [edit, setEdit] = useState(null);
  return (
    <>
      <p className="muted small">Only you can see these. They are not shared with anyone, including the Super Admin.</p>
      <Form key={edit?.id || 'new'} reset={!edit} onSubmit={async (d) => { if (!d.title?.trim() && !d.body?.trim()) throw Object.assign(new Error('v'), { fields: { body: 'Write something first.' } }); if (edit) { await act.saveNoteMine(edit.id, { title: d.title, body: d.body }); setEdit(null); } else await act.addNoteMine({ title: d.title, body: d.body }); toast('Saved.'); }}>
        <Field label="Title" name="title" id="pn-title" defaultValue={edit?.title || ''} /><Field label="Note" name="body" id="pn-body" type="textarea" defaultValue={edit?.body || ''} />
        <div className="toolbar"><button className="btn sm" type="submit">{edit ? 'Save changes' : 'Add note'}</button>{edit && <button type="button" className="btn ghost sm" onClick={() => setEdit(null)}>Cancel</button>}</div>
      </Form>
      <div className="list">{db.notes.map((n) => <div className="item" key={n.id}><div><div className="t">{n.title || 'Untitled'}</div><div className="small" style={{ whiteSpace: 'pre-wrap' }}>{n.body}</div></div>
        <span style={{ whiteSpace: 'nowrap' }}><button className="btn ghost sm" onClick={() => setEdit(n)}>Edit</button> <button className="btn ghost sm" onClick={() => attempt(() => act.deleteNoteMine(n.id))}>Delete</button></span></div>)}{!db.notes.length && <p className="muted small">No private notes yet.</p>}</div>
    </>
  );
}
