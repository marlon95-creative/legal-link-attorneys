import { norm } from './utils.js';
export function nameScore(a, b) {
  const x = norm(a), y = norm(b); if (!x || !y) return 0; if (x === y) return 1;
  const tx = new Set(x.split(' ')), ty = new Set(y.split(' ')); const common = [...tx].filter((t) => ty.has(t) && t.length > 2).length;
  if (!common) return 0; return common / Math.min(tx.size, ty.size) >= 0.67 && common >= Math.min(2, tx.size, ty.size) ? 0.75 : 0;
}
export function findDuplicateClients(db, name, extra = {}) {
  const out = [];
  db.clients.forEach((c) => {
    let score = nameScore(name, c.name); let why = score === 1 ? 'Exact name' : score ? 'Similar name' : '';
    if (extra.email && c.email && c.email.toLowerCase() === extra.email.toLowerCase()) { score = 1; why = 'Same email'; }
    if (extra.phone && c.phone && c.phone.replace(/\D/g, '') === extra.phone.replace(/\D/g, '')) { score = 1; why = 'Same phone'; }
    if (extra.regNo && c.regNo && c.regNo.toLowerCase() === extra.regNo.toLowerCase()) { score = 1; why = 'Same registration number'; }
    if (score) out.push({ client: c, score, why });
  });
  return out.sort((a, b) => b.score - a.score);
}
/* The case's own client is checked only against opposing or related roles in other matters. */
export function runConflictCheck(db, names, clientId) {
  const hits = []; const own = clientId ? db.clients.find((c) => c.id === clientId)?.name : null; const adverse = /opposing|defendant|respondent|related|guarantor|lender/i;
  names.map((n) => String(n).trim()).filter(Boolean).forEach((n) => {
    const isOwn = own && nameScore(n, own) === 1;
    if (!isOwn) db.clients.forEach((c) => {
      const s = nameScore(n, c.name); if (s) hits.push({ name: n, with: c.name, role: 'Existing or former client', level: s === 1 ? 'Exact' : 'Similar' });
      (c.contacts || []).forEach((p) => { const s2 = nameScore(n, p.name); if (s2) hits.push({ name: n, with: p.name, role: `${p.role} of ${c.name}`, level: s2 === 1 ? 'Exact' : 'Similar' }); });
    });
    db.matters.forEach((m) => m.parties.forEach((p) => { const s = nameScore(n, p.name); if (!s || (isOwn && !adverse.test(p.role))) return; hits.push({ name: n, with: p.name, role: `${p.role} in ${m.ref || 'pending matter'}`, level: s === 1 ? 'Exact' : 'Similar' }); }));
  });
  const seen = new Set(); return hits.filter((h) => { const k = h.name + '|' + h.with + '|' + h.role; if (seen.has(k)) return false; seen.add(k); return true; });
}
