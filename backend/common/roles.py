"""Permission matrix. Pure data: safe to import from models.

The firm is small, so there are only two roles:
  * superadmin: oversees everything (staff accounts, passwords, deletions, lawyer profiles, settings, audit log, reports).
  * staff: every other employee. All staff have exactly the same privileges. Job titles are free text and carry no power.
Permissions are enforced on the server only. They are never sent to the browser, so staff cannot see what they are.
"""
ROLES = ('superadmin', 'staff')

STAFF_PERMS = {
    'clients.read', 'clients.write', 'matters.read', 'matters.update', 'case.open', 'matters.grant',
    'docs.read', 'docs.upload', 'docs.delete', 'docs.generate', 'work.rw', 'comms.rw',
    'billing.read', 'billing.write', 'leads.read', 'leads.write', 'team.read', 'feed.rw', 'profile.edit',
}
ADMIN_ONLY = {'team.manage', 'settings.write', 'audit.read', 'case.approve', 'reports.read', 'finance.reports', 'lawyers.manage', 'delete.any'}

MATRIX = {'staff': STAFF_PERMS}
ALL_PERMS = sorted(STAFF_PERMS | ADMIN_ONLY)
