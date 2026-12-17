import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { Link } from '../lib/router.jsx';
import logoUrl from '../assets/logo.jpg';

export const Logo = ({ size = 'nav' }) => (
  <Link to="/" className={'logo logo-' + size} aria-label="Legal Link Attorneys, home"><img src={logoUrl} alt="Legal Link Attorneys, Notaries Public and Commissioner for Oaths" /></Link>
);
export const Pill = ({ kind = '', children }) => <span className={'pill ' + kind}>{children}</span>;
export const Panel = ({ title, actions, children }) => (
  <section className="panel"><header><h3>{title}</h3>{actions && <div className="toolbar">{actions}</div>}</header><div className="body">{children}</div></section>
);
export const PageHead = ({ title, sub, children }) => (
  <div className="page-head"><div><h1>{title}</h1>{sub && <p className="sub">{sub}</p>}</div><div className="toolbar">{children}</div></div>
);
export const Note = ({ kind = '', children, ...r }) => <div className={'note ' + kind} {...r}>{children}</div>;
export const Empty = ({ children }) => <div className="empty">{children}</div>;
export const KV = ({ rows }) => <dl className="kv">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v || '—'}</dd></div>)}</dl>;
export const Kpi = ({ to, value, label, urgent }) => {
  const c = 'kpi' + (urgent && Number(value) ? ' urgent' : '');
  const inner = <><span className="v tnum">{value}</span><span className="l">{label}</span></>;
  return to ? <Link to={to} className={c}>{inner}</Link> : <div className={c}>{inner}</div>;
};
export function Table({ heads, children, empty = 'Nothing to show yet.' }) {
  const rows = Array.isArray(children) ? children.flat().filter(Boolean) : children ? [children] : [];
  return (
    <div className="tbl-wrap"><table><thead><tr>{heads.map((h, i) => { const o = typeof h === 'object'; return <th key={i} className={o && h.num ? 'num' : ''}>{o ? h.t : h}</th>; })}</tr></thead>
      <tbody>{rows.length ? rows : <tr><td colSpan={heads.length} className="empty">{empty}</td></tr>}</tbody></table></div>
  );
}
export function Tabs({ tabs, current, onPick, hrefFor }) {
  return (
    <div className="tabs" role="tablist">{tabs.map(([k, l]) => hrefFor
      ? <Link key={k} to={hrefFor(k)} role="tab" aria-selected={current === k}>{l}</Link>
      : <button key={k} role="tab" aria-selected={current === k} onClick={() => onPick(k)}>{l}</button>)}</div>
  );
}
export const Stages = ({ items, current, doneBefore }) => (
  <div className="stages">{items.map((s, i) => <span key={s} className={'stage' + (doneBefore != null && i < doneBefore ? ' done' : '') + (s === current || i === doneBefore ? ' cur' : '')}>{s}</span>)}</div>
);

/* Forms: uncontrolled inputs, errors shown beside the field */
const FormCtx = createContext({});
export function Form({ onSubmit, children, reset, ...rest }) {
  const [errors, setErrors] = useState({}); const [busy, setBusy] = useState(false); const ref = useRef(null); const lock = useRef(false);
  const submit = async (e) => {
    e.preventDefault(); if (lock.current) return; const f = e.currentTarget; const sub = e.nativeEvent.submitter; const data = {};
    new FormData(f).forEach((v, k) => { data[k] = v; });
    lock.current = true; setBusy(true); setErrors({});
    try { await onSubmit(data, f, sub); if (reset && f.isConnected) f.reset(); }
    catch (err) {
      if (err.fields && Object.keys(err.fields).length) { const clean = Object.fromEntries(Object.entries(err.fields).filter(([, v]) => v)); setErrors(clean); setTimeout(() => { const k = Object.keys(clean)[0]; f.elements[k]?.focus?.(); }, 0); if (clean.form) toast(clean.form, true); }
      else window.dispatchEvent(new CustomEvent('lla-toast', { detail: { msg: err.message || 'Something went wrong.', bad: true } }));
    } finally { lock.current = false; setBusy(false); }
  };
  return <FormCtx.Provider value={{ errors, setErrors, busy }}><form ref={ref} onSubmit={submit} noValidate aria-busy={busy} {...rest}>{children}</form></FormCtx.Provider>;
}
export const useFormErrors = () => useContext(FormCtx);
export function Field({ label, name, type = 'text', options, defaultValue = '', required, hint, rows, id, onChange, className = '', ...rest }) {
  const { errors } = useContext(FormCtx); const err = errors?.[name]; const fid = id || 'f-' + name;
  let ctl;
  const common = { id: fid, name, 'aria-invalid': err ? 'true' : undefined, 'aria-describedby': err ? fid + '-err' : undefined, onChange, ...rest };
  if (options) ctl = <select {...common} defaultValue={defaultValue}>{options.map((o) => { const [v, l] = Array.isArray(o) ? o : [o, o]; return <option key={v} value={v}>{l}</option>; })}</select>;
  else if (type === 'textarea') ctl = <textarea {...common} defaultValue={defaultValue} rows={rows} />;
  else ctl = <input {...common} type={type} defaultValue={defaultValue} />;
  return <div className={'field ' + className}><label htmlFor={fid}>{label}{required && <span aria-hidden="true"> *</span>}</label>{ctl}{hint && <div className="hint">{hint}</div>}{err && <div className="err" id={fid + '-err'} role="alert">{err}</div>}</div>;
}

/* Toasts and modal */
export function Toasts() {
  const [items, setItems] = useState([]);
  useEffect(() => { const h = (e) => { const id = Math.random(); setItems((x) => [...x, { id, ...e.detail }]); setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 4200); }; window.addEventListener('lla-toast', h); return () => window.removeEventListener('lla-toast', h); }, []);
  return <div className="toasts" role="status" aria-live="polite">{items.map((t) => <div key={t.id} className={'toast' + (t.bad ? ' bad' : '')}>{t.msg}</div>)}</div>;
}
export const toast = (msg, bad) => window.dispatchEvent(new CustomEvent('lla-toast', { detail: { msg, bad } }));
export const attempt = async (fn) => { try { return await fn(); } catch (e) { if (e.fields) throw e; toast(e.message || 'Something went wrong.', true); } };
export function Modal({ title, onClose, children }) {
  useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k); }, [onClose]);
  return (
    <div className="modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}><header><h3>{title}</h3><button className="btn ghost sm" onClick={onClose}>Close</button></header>{children}</div>
    </div>
  );
}
export const Search = ({ value, onChange, placeholder = 'Search', id }) => <input type="search" id={id} value={value} placeholder={placeholder} aria-label={placeholder} onChange={(e) => onChange(e.target.value)} />;
export const Select = ({ value, onChange, label, options, all = true, id }) => (
  <select id={id} value={value} aria-label={label} onChange={(e) => onChange(e.target.value)}>{all && <option value="">{label}: all</option>}{options.map((o) => { const [v, l] = Array.isArray(o) ? o : [o, o]; return <option key={v} value={v}>{l}</option>; })}</select>
);
