import { useState } from 'react';
import { DeleteBtn } from './confirm.jsx';
import { Field, Form, Pill, Table, attempt, toast } from './ui.jsx';
import { MatterLink, matterOf, prioPill, staffOptions, userName, visibleMatters } from './shared.jsx';
import { useStore } from '../store.jsx';
import { PRIORITIES } from '../data/constants.js';
import { fmtDate, todayISO } from '../lib/utils.js';

export function TaskForm({ matterId }) {
  const { db, user, act } = useStore(); const visible = visibleMatters(db, user);
  return (
    <Form reset onSubmit={async (d) => { await act.addTask({ ...d, matterId: matterId || d.matterId }); toast('Task added.'); }}>
      <div className="row"><Field label="Task" name="title" required id={'f-title-' + (matterId || 'g')} />
        {!matterId && <Field label="Matter" name="matterId" id="f-task-matter" options={visible.map((m) => [m.id, m.title])} />}
        <Field label="Assignee" name="assignee" id={'f-as-' + (matterId || 'g')} options={staffOptions(db)} defaultValue={user.id} /><Field label="Priority" name="priority" id={'f-pr-' + (matterId || 'g')} options={PRIORITIES} defaultValue="Normal" /><Field label="Due" name="due" type="date" id={'f-due-' + (matterId || 'g')} /></div>
      <div><button className="btn sm" type="submit">Add task</button></div>
    </Form>
  );
}

export function TaskRow({ t, showMatter }) {
  const { db, act } = useStore(); const od = t.status !== 'Done' && t.due && t.due < todayISO(); const [txt, setTxt] = useState('');
  const send = (kind) => { if (!txt.trim()) { toast('Write something first.', true); return; } attempt(async () => { await act.taskNote(t.id, kind, txt.trim()); setTxt(''); }); };
  return (
    <tr>
      <td><strong style={t.status === 'Done' ? { textDecoration: 'line-through' } : undefined}>{t.title}</strong>
        {showMatter && <div className="small"><MatterLink m={matterOf(db, t.matterId)} /></div>}
        {t.subtasks.length > 0 && <div className="small muted">{t.subtasks.map((s, i) => <label key={i} style={{ display: 'block' }}><input type="checkbox" checked={s.done} onChange={() => attempt(() => act.toggleSub(t.id, i))} /> {s.t}</label>)}</div>}
        {t.comments.length > 0 && <div className="small muted">{t.comments.map((c, i) => <div key={i}>{userName(db, c.by)}: {c.t}</div>)}</div>}
        <div className="toolbar" style={{ marginTop: 6 }}><input type="text" value={txt} onChange={(e) => setTxt(e.target.value)} placeholder="Comment or subtask" aria-label={`Comment or subtask for ${t.title}`} /><button className="btn ghost sm" onClick={() => send('comment')}>Comment</button><button className="btn ghost sm" onClick={() => send('sub')}>Add subtask</button></div></td>
      <td>{prioPill(t.priority)}</td><td className="small">{userName(db, t.assignee)}</td><td>{t.due ? (od ? <Pill kind="bad">Overdue · {fmtDate(t.due)}</Pill> : fmtDate(t.due)) : '—'}</td>
      <td><select value={t.status} onChange={(e) => attempt(() => act.setTask(t.id, { status: e.target.value }))} aria-label={`Status for ${t.title}`}>{['Open', 'In Progress', 'Done'].map((s) => <option key={s}>{s}</option>)}</select><div><DeleteBtn what="this task" onDelete={() => act.deleteTask(t.id)} /></div></td>
    </tr>
  );
}
export const TaskTable = ({ tasks, showMatter, empty }) => <Table heads={['Task', 'Priority', 'Assignee', 'Due', 'Status']} empty={empty || 'No tasks.'}>{tasks.map((t) => <TaskRow key={t.id} t={t} showMatter={showMatter} />)}</Table>;

export function EventForm({ matterId }) {
  const { db, act } = useStore(); const m = matterOf(db, matterId); const s = '-' + matterId;
  return (
    <Form reset onSubmit={async (d) => { await act.addEvent({ matterId, ...d }); toast('Event added.'); }}>
      <div className="row"><Field label="Type" name="kind" id={'f-kind' + s} options={['Hearing', 'Mention', 'Judgment', 'Appointment', 'Other court event']} /><Field label="Date" name="date" type="date" required id={'f-date' + s} /><Field label="Time" name="time" type="time" required id={'f-time' + s} /></div>
      <div className="row"><Field label="Court or authority" name="court" id={'f-court' + s} /><Field label="Case number" name="caseNo" id={'f-case' + s} defaultValue={m?.externalNo || ''} /><Field label="Judge / magistrate" name="judge" id={'f-judge' + s} /><Field label="Location" name="location" id={'f-loc' + s} /></div>
      <div className="row"><Field label="Advocate" name="advocate" id={'f-adv' + s} options={staffOptions(db)} defaultValue={m?.lead} /><Field label="Clerk" name="clerk" id={'f-clerk' + s} options={[['', 'None'], ...staffOptions(db)]} /><Field label="Required documents" name="docs" id={'f-docs' + s} /><Field label="Notes" name="notes" id={'f-notes' + s} /></div>
      <div><button className="btn sm" type="submit">Add event</button></div>
    </Form>
  );
}

export const Thread = ({ msgs, hideFlags }) => {
  const { db, user, act } = useStore();
  return <div className="grid">{msgs.map((g) => <div className={'msg' + (g.authorId === user.id ? ' mine' : '')} key={g.id}><div className="who">{userName(db, g.authorId)} {!hideFlags && (g.internal ? <Pill kind="warn">Team note</Pill> : <Pill kind="info">Client communication record</Pill>)} <span className="muted small">{new Date(g.at).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}</span></div>{g.body}<div><DeleteBtn what="this message" onDelete={() => act.deleteMessage(g.id)} /></div></div>)}{!msgs.length && <div className="empty">No messages yet.</div>}</div>;
};
export function MessageForm({ matterId, client }) {
  const { act } = useStore();
  return (
    <Form reset onSubmit={async (d) => { await act.postMessage(matterId, d.body, !!d.internal); toast('Message posted.'); }}>
      <Field label="New entry" name="body" type="textarea" id={'f-body-' + matterId} hint="Clients do not have accounts. Use this to note what was said or sent to a client by email, phone or WhatsApp, or to leave a note for the team." />
      <label style={{ display: 'flex', gap: 8 }}><input type="checkbox" name="internal" value="1" defaultChecked /> Team note only (untick to record a communication with the client)</label>
      <div><button className="btn sm" type="submit">Save entry</button></div>
    </Form>
  );
}
