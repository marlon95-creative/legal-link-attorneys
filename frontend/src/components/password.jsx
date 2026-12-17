import { useState } from 'react';
import { Field } from './ui.jsx';

/* A strong random password made in the browser with the Web Crypto API. It meets the server policy:
   12+ characters with upper case, lower case, a digit and a symbol. */
export function generatePassword(len = 16) {
  const sets = ['ABCDEFGHJKLMNPQRSTUVWXYZ', 'abcdefghijkmnopqrstuvwxyz', '23456789', '!@#$%^&*-_=+?'];
  const all = sets.join(''); const rnd = (n) => { const b = new Uint32Array(1); const lim = Math.floor(0x100000000 / n) * n; let v; do { crypto.getRandomValues(b); v = b[0]; } while (v >= lim); return v % n; };
  const out = sets.map((s) => s[rnd(s.length)]); while (out.length < len) out.push(all[rnd(all.length)]);
  for (let i = out.length - 1; i > 0; i--) { const j = rnd(i + 1); [out[i], out[j]] = [out[j], out[i]]; }
  return out.join('');
}

/* Two matching password fields plus a generator and a show/hide switch (inputs stay uncontrolled). */
export function PasswordPair({ prefix = 'pw', label = 'Password', name = 'newPassword', person = '' }) {
  const [show, setShow] = useState(false);
  const gen = () => { const p = generatePassword(); ['pw', 'cf'].forEach((k) => { const el = document.getElementById(`${prefix}-${k}`); if (el) el.value = p; }); setShow(true); };
  const t = show ? 'text' : 'password';
  return (
    <>
      <Field label={label} name={name} id={`${prefix}-pw`} type={t} autoComplete="new-password" required hint={`At least 12 characters with upper case, lower case, a number and a symbol${person ? `, and not containing "${person}"` : ''}.`} />
      <Field label="Confirm password" name="confirm" id={`${prefix}-cf`} type={t} autoComplete="new-password" required />
      <div className="toolbar"><button type="button" className="btn ghost sm" onClick={gen}>Generate strong password</button><button type="button" className="btn ghost sm" onClick={() => setShow((x) => !x)}>{show ? 'Hide' : 'Show'} password</button></div>
    </>
  );
}
