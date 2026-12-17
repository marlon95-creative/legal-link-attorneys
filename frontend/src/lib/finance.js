import { todayISO } from './utils.js';
export const invTotal = (i) => i.lines.reduce((s, l) => s + l.qty * l.rate, 0);
export const invPaid = (db, i) => db.payments.filter((p) => p.invoiceId === i.id).reduce((s, p) => s + p.amount, 0);
export const invBalance = (db, i) => invTotal(i) - invPaid(db, i);
export function invState(db, i) { if (i.status === 'Cancelled') return 'Cancelled'; if (invBalance(db, i) <= 0) return 'Paid'; if (i.due < todayISO()) return 'Overdue'; return invPaid(db, i) > 0 ? 'Part-paid' : 'Outstanding'; }
export const clientBalance = (db, cid) => db.invoices.filter((i) => i.clientId === cid && i.status !== 'Cancelled').reduce((s, i) => s + invBalance(db, i), 0);
