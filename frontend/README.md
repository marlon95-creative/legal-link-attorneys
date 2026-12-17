# Legal Link Attorneys: React website and staff portal

React 19 front end for Legal Link Attorneys Limited. It has two halves:

1. **Public website** for visitors (home, about, practice areas, advocates, contact, consultation request). Visitors
   never see a login or registration page and never get an account.
2. **Staff portal** (`#/portal/...`) for firm personnel only, driven by the Django REST API in `../backend`.

All data comes from the API. There is **no seed or sample data** in this project: every list starts empty and fills from
the database after a staff member signs in.

## Run it
```bash
cp .env.example .env     # set VITE_STAFF_LOGIN_PATH, firm phone/WhatsApp, etc.
npm install
npm run dev              # Vite on :5173, forwards /api to Django on :8000 (see vite.config.js)
npm run build            # production build in dist/ (serve it from the same domain as the API)
node build-single.mjs    # optional: one self-contained dist/index.html (needs esbuild)
```
Start the backend first (see `../backend/README.md`; for plain-`http` development use `DJANGO_DEBUG=true` and
`LLA_COOKIE_SECURE=false`). Production: serve `dist/` and proxy `/api/` to Django on the **same domain**, so the
session cookie stays first-party (SameSite=Strict) and no CORS is needed. All requests use relative `/api/v1`.

## How staff get in (and why the public cannot)
- No link, button, route or sitemap entry for sign-in exists on the public site. The sign-in form lives at
  `https://your-site/#/staff-access`. Change that path with `VITE_STAFF_LOGIN_PATH` before building, and tell staff the
  address. This only keeps the page out of sight; **real protection is server-side** (credentials, lockout,
  permission checks on every API call).
- There is no registration page for the public. Only the **Super Admin** can create staff accounts, at
  `#/portal/team/new` (name, work email, access, optional title, phone, temporary password with a strong-password generator).
  The new person must choose their own password at first sign-in.
- **Password reset is done by the Super Admin**: Staff management → *Reset password*. The staff member is signed out
  everywhere and must set a new password at next sign-in. The Super Admin can also edit, deactivate and delete staff accounts.
- First Super Admin: created on the server with `bootstrap_admin` (see the backend README). No default credentials.
- Anyone opening a `#/portal/...` address while signed out is sent to the home page. Unknown paths show a 404 page.
- Clients have no accounts. They contact the firm by the email address, phone and WhatsApp shown on the Contact page and
  footer, or the **service request** form, which saves an enquiry (visible to staff under *Leads and enquiries*) and
  e-mails the firm's professional address.

## Two roles, hidden permissions
Only **Super Admin** and **staff**. All staff have identical access; a job title is free text that each person edits on
*My account* (the Super Admin can edit any title) and changes nothing. The browser never receives a role name or a
permission list for staff: it only learns `admin: true|false` for the signed-in person (`src/lib/roles.js`). Roles, the
"what each role can do" table, reset password, deactivate and delete exist **only on the Super Admin's Staff management
page**; staff get a plain *Staff directory*. Hiding a button is cosmetic; the API enforces everything.

## What each page does and which endpoints it calls
All calls go through `src/lib/api.js` (relative `/api/v1`, cookie session, `X-Requested-With` header) and `src/store.jsx`.

| Page (route) | Who | What it does | Endpoints |
|---|---|---|---|
| Public: Home, About, Practice areas, Contact, Consultation | everyone | content from the company profile; the forms save an enquiry and e-mail the firm | POST `/public/service-requests` |
| Public: Our advocates (`#/lawyers`) | everyone | the live list of lawyers/advocates with photos, bio, areas, languages and contact; refreshes every 30 s; also fills the consultation form's lawyer list | GET `/public/lawyers`, `/public/lawyers/{id}/photo` |
| Staff sign-in (`#/staff-access`), forced password change | staff | sign in; replace a temporary password | POST `/auth/login`, `/auth/change-password`, GET `/auth/session` |
| Dashboard | staff + Super Admin | my hearings, deadlines, tasks, reviews, enquiries, fees, firm updates, team workload, and **every registered case in brief** | GET `/matters`, `/tasks`, `/events`, `/deadlines`, `/documents`, `/notices`, `/case-tracker` |
| Case tracker | staff + Super Admin | every case, read-only, always in this order: 1 parties, 2 nature, 3 lawyers/advocates, 4 judges, 5 billings and payments, 6 documents, 7 court orders, 8 court decision, 9 proceedings. Only team members get an *Open case workspace* link. No notes, document contents or enquiry text | GET `/case-tracker` |
| Firm feed | staff + Super Admin | announcements, private direct messages, automatic updates (unread badge); **My private notes** (visible to nobody else) | GET/POST `/notices`, POST `/notices/read`, DELETE `/notices/{id}`, `/my/notes` |
| Leads and enquiries | staff + Super Admin | unassigned enquiries are private (reference, practice area, date only) until *Take enquiry*; the Super Admin can assign and delete | GET `/leads`, POST `/leads/{id}/claim`, PATCH/DELETE `/leads/{id}` |
| Clients, client page | staff | clients; people linked to a company (directors, secretary, contacts: add/edit/remove); the client's documents, upload and generate | `/clients`, `/clients/{id}/contacts`, `/documents`, `/documents/generate` |
| Matters / Cases and workspace | staff on the case | open a case, overview, team, hearings, **Court and decision** (judges, court orders, decision, proceedings), tasks, notes, correspondence, time and billing, documents; Super Admin also sees the activity history and can delete | `/matters`, `/orders`, `/proceedings`, `/events`, `/tasks`, `/messages`, `/documents` |
| Documents | staff | add or remove letters, opinions and case papers for any client; **Generate a document** from a template (engagement letter, demand letter, legal opinion, board resolution, letter of authority, minutes, general letter). Company clients: pick the individual known through the company; the result is stored as a Draft with the client's documents | `/documents`, `/document-templates`, `/documents/generate` |
| Calendar, Legal Deadlines, Tasks, Communications, Billing | staff | as named | `/events`, `/deadlines`, `/tasks`, `/messages`, `/invoices`, `/payments`, `/quotes`, `/expenses`, `/time-entries` |
| My account | staff + Super Admin | edit title and phone, change password | PATCH `/auth/profile`, POST `/auth/change-password` |
| Staff directory | staff | colleagues, titles, contact, workload (no roles) | GET `/users` |
| Staff management | Super Admin | create staff, roles, reset password, edit, deactivate, **delete** | `/users`, `/users/{id}`, `/users/{id}/reset-password` |
| Lawyers and advocates | Super Admin | add lawyers/advocates with every field, photo, link to a staff account, publish/hide, remove those who left; one click imports the four advocates named in the company profile. Changes appear on the public page at once | `/lawyers`, `/lawyers/{id}/photo` |
| Reports, Settings and audit log | Super Admin | reports; workflow settings; the audit log | `/settings`, `/audit` |

Super Admin **delete** buttons appear wherever something can be removed (tasks, events, deadlines, messages, notes, enquiries,
clients, cases, invoices, payments, expenses, fee proposals, court orders, proceedings, feed items, staff, lawyers). Each asks
for confirmation; things that still have records attached ask a second time and then remove everything attached.

## Keeping everyone in step
The portal checks the firm feed, case tracker, enquiries and staff list about every 20 seconds while the tab is visible, and
reloads the work lists when someone else's activity shows up in the feed. Changes you make appear immediately.

## Checked
Built with esbuild and exercised in Chromium against the real Django API: forced password change, staff vs Super Admin
screens, no role or permission text for staff, title edit, case tracker order and privacy, court tab, document
generation, enquiry privacy and claiming, feed, lawyers add/photo/remove reflected on the public page, deleting a case and
the audit entry, a 375 px-wide pass with no horizontal overflow, and no browser console errors. Not tested: real SMTP
delivery, production HTTPS, other browsers.
