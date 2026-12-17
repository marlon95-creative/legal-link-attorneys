/* Interface visibility only. The server enforces every permission on every request, so hiding a button here never grants or protects
   anything by itself. Staff are all equal, so the browser only needs to know one thing: is this the Super Admin? The server sends that as
   a single `admin` flag and never sends a role name or a permission list to a staff member. */
const ADMIN_ONLY = new Set(['team.manage', 'settings.write', 'audit.read', 'case.approve', 'reports.read', 'finance.reports', 'lawyers.manage', 'delete.any']);
export function can(user, perm) { return !!user && (!ADMIN_ONLY.has(perm) || user.admin === true); }
export const isAdmin = (user) => !!user && user.admin === true;
/* Matter visibility is decided by the server: every list it returns already contains only matters this person may open. */
export function canSeeMatter(user) { return !!user; }
