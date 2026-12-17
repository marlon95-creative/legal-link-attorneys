import { useState } from 'react';
import { toast } from './ui.jsx';
import { useStore } from '../store.jsx';
import { isAdmin } from '../lib/roles.js';

/* Delete button shown to the Super Admin only (the server refuses everyone else anyway). It asks twice when something still depends on the
   record: the server answers HAS_DEPENDENTS with a plain-language list, and a second confirmation deletes everything attached to it. */
export function DeleteBtn({ onDelete, what = 'this record', label = 'Delete' }) {
  const { user } = useStore(); const [step, setStep] = useState(0); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  if (!isAdmin(user)) return null;
  const go = async (cascade) => {
    if (busy) return; setBusy(true);
    try { await onDelete(cascade); toast('Deleted.'); setStep(0); }
    catch (e) { if (e.code === 'HAS_DEPENDENTS') { setMsg(e.message); setStep(2); } else { toast(e.message || 'Could not delete.', true); setStep(0); } }
    finally { setBusy(false); }
  };
  if (step === 0) return <button type="button" className="btn ghost sm danger-text" onClick={() => setStep(1)}>{label}</button>;
  return (
    <span className="confirm" role="alert">
      <span className="small">{step === 2 ? msg : `Delete ${what}? This cannot be undone.`}</span>
      <button type="button" className="btn danger sm" disabled={busy} onClick={() => go(step === 2)}>{step === 2 ? 'Delete everything' : 'Confirm delete'}</button>
      <button type="button" className="btn ghost sm" onClick={() => setStep(0)}>Cancel</button>
    </span>
  );
}
