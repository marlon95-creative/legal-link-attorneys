# Legal Link Attorneys: Django REST API

Django 6 + **Django REST Framework**, PostgreSQL database **`defaultdb`**, versioned under `/api/v1/`.
The React website in `../frontend` talks to this API (its README maps every page to the endpoints it uses).

## How access works
* Only firm staff have accounts. There is **no public registration**: `POST /api/v1/users` needs the Super Admin.
  Clients never get accounts; they reach the firm through the public service-request form.
* **Two roles only**: `superadmin` (the super user) and `staff`. Every staff member has exactly the same access.
  A staff member's *job title* is free text they can edit themselves and **carries no power**.
* **Permissions are invisible to staff.** The API never sends a role name or a permission list to a staff member:
  `/auth/me` returns only `admin: true|false`, and `/users` returns roles only to the Super Admin. The matrix lives in
  `common/roles.py` and is enforced on every request (a view action with no declaration is denied).
* What only the **Super Admin** can do: create staff, reset passwords, change roles, deactivate/delete staff, assign
  enquiries, approve conflict reviews, manage lawyers and advocates, reports, settings, the **audit log**, and every
  **delete** (task, event, deadline, message, note, enquiry, document owner records, invoice, payment, expense, quote,
  time entry, client, matter, order, proceeding, staff, lawyer profile). Staff can delete only documents they manage.
  Deleting something that still has records attached answers `409 HAS_DEPENDENTS`; repeat with `?cascade=1` to confirm.
* **Independent workspaces, shared awareness.** Staff open the full workspace only of cases they are on (lead, team or
  granted access). Everybody sees the **read-only case tracker**, and the **firm feed** carries automatic one-line
  updates (case opened, hearing set, payment received, new enquiry, lawyer added) so nothing is missed. Updates never
  contain private text (notes, document contents, enquiry messages). Private notes belong to one person only.
* **Enquiry privacy.** Until a staff member takes it (or the Super Admin assigns it), an enquiry shows staff only its
  reference, kind, practice area and date. A consultation request for a named lawyer goes straight to that lawyer's linked
  staff account.

## Run it on your computer (localhost)
You need Python 3.12+, PostgreSQL 14+ and (for the website) Node 20+.
```bash
cd backend
python -m venv venv && . venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
createdb defaultdb                                     # or create "defaultdb" in pgAdmin
cp .env.example .env                                   # edit the values, then load them:
set -a; . ./.env; set +a                               # Windows: set each variable, or use a tool such as direnv
export DJANGO_DEBUG=true LLA_COOKIE_SECURE=false LLA_FORCE_HTTPS=false   # local only: plain http:// needs these
python manage.py migrate
python manage.py createcachetable                      # used by login lock-out and rate limits
LLA_BOOTSTRAP_ADMIN_EMAIL=you@firm.co.tz LLA_BOOTSTRAP_ADMIN_PASSWORD='a-long-Str0ng!password' python manage.py bootstrap_admin
python manage.py runserver 8000                        # development server
```
Then in another terminal: `cd frontend && npm install && npm run dev` and open http://localhost:5173. Vite forwards
`/api` to Django, so cookies stay same-origin. The staff sign-in is **not linked anywhere**: open
`http://localhost:5173/#/staff-access` and sign in with the Super Admin you just created (you will be asked to choose a new
password). Create staff from **Staff management**. If email is not configured, service requests are still saved as
enquiries (the e-mail is printed in the server log instead of being sent until SMTP is set).

`bootstrap_admin` creates the first Super Admin **only when no users exist**. There are no default accounts and no seed data.

## Put it on a server (Ubuntu example)
1. **Install**: `sudo apt install python3-venv postgresql nginx certbot python3-certbot-nginx`.
2. **Database**: `sudo -u postgres psql -c "CREATE DATABASE defaultdb;"` and use a dedicated user with a strong password
   if you prefer (`CREATE USER lla ...; GRANT ALL ON DATABASE defaultdb TO lla;` plus `ALTER DATABASE defaultdb OWNER TO lla;`).
   Allow only the API host to reach PostgreSQL.
3. **Code**: put `backend/` in `/srv/lla/backend`, create a venv there, `pip install -r requirements.txt`.
4. **Settings**: copy `.env.example` to `/srv/lla/.env` (mode 600) and set `DJANGO_SECRET_KEY`, `LLA_JWT_SECRET`
   (long random strings: `python -c "import secrets;print(secrets.token_urlsafe(64))"`), `DJANGO_ALLOWED_HOSTS=yourdomain`,
   database values, the SMTP values for the firm mailbox, `LLA_STORAGE_DIR=/var/lib/lla/storage`
   (`sudo mkdir -p /var/lib/lla/storage && sudo chown www-data /var/lib/lla/storage`), and keep
   `DJANGO_DEBUG=false`, `LLA_COOKIE_SECURE=true`, `LLA_FORCE_HTTPS=true`, `LLA_BEHIND_PROXY=true`.
5. **Prepare**: load the env, then `python manage.py migrate && python manage.py createcachetable && python manage.py bootstrap_admin`.
6. **Run with systemd** (`/etc/systemd/system/lla.service`):
   ```ini
   [Service]
   User=www-data
   WorkingDirectory=/srv/lla/backend
   EnvironmentFile=/srv/lla/.env
   ExecStart=/srv/lla/backend/venv/bin/gunicorn config.wsgi:application -c gunicorn.conf.py --bind 127.0.0.1:8000
   Restart=always
   [Install]
   WantedBy=multi-user.target
   ```
   `sudo systemctl enable --now lla`.
7. **Website**: `cd frontend && npm install && npm run build`, copy `dist/` to `/var/www/lla`.
8. **nginx** (one domain for both, so cookies are same-origin and no CORS is needed):
   ```nginx
   server {
     server_name yourdomain.co.tz;
     root /var/www/lla;
     location /api/ { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host;
                      proxy_set_header X-Forwarded-For $remote_addr; proxy_set_header X-Forwarded-Proto $scheme;
                      client_max_body_size 25m; }
     location / { try_files $uri /index.html; }
   }
   ```
   Then `sudo certbot --nginx -d yourdomain.co.tz` for HTTPS. The staff sign-in is at `https://yourdomain.co.tz/#/staff-access`
   (change the address with `VITE_STAFF_LOGIN_PATH` when building so it is not guessable).
9. **Backups**: schedule `pg_dump defaultdb` and a copy of `/var/lib/lla/storage` (the uploaded documents).

**Docker alternative**: `docker compose up --build` starts PostgreSQL (`defaultdb`) and the API (migrations, cache table,
first admin and gunicorn run in `entrypoint.sh`). Set the secrets in `.env` first and put it behind HTTPS.

## Many staff at the same time
* `gunicorn.conf.py` runs several worker processes with threads (`LLA_WORKERS` x `LLA_THREADS`, default up to 5 x 4 = 20
  requests in flight), recycles workers periodically and allows 60 s for uploads and document generation.
* Database connections are reused (`CONN_MAX_AGE`) and health-checked. PostgreSQL `max_connections` must be above
  workers x threads (the default of 100 is enough).
* The login IP limit counts **failed** attempts only (40 per 5 minutes), so a whole office behind one public IP can sign in
  together while password guessing is still stopped; per-email lock-out remains (5 failures / 15 minutes).
* The browser polls the lightweight feed every ~20 seconds, only while the tab is visible.
* Measured here: 25 staff signed in at once, ~1,700 mixed requests (case tracker, feed, lists, creating clients and
  cases, posting, generating documents) with no server errors, p95 about 0.45 s on a small test machine.
  Measure again on your own server; give it 2+ CPU cores.

## Security controls (implemented and tested)
* Sessions: JWT (HS256, pinned) in an **HttpOnly, SameSite=Strict, Secure** cookie scoped to `/api/`; never exposed to
  scripts. 30-minute sliding idle expiry, 8-hour absolute. A `token_version` ends all of a person's sessions on password
  reset, deactivation or role change.
* Passwords: Argon2, 12+ characters with upper/lower/digit/symbol. Admin-set passwords are temporary: the person can do
  nothing except change it (`mustChangePassword`). Staff change their own password at any time.
* Brute force: per-email lock-out, per-IP failure limit, public form limited to 5/hour, public reads limited.
* CSRF: every non-GET request needs `X-Requested-With: LLA-WEB` on top of SameSite=Strict.
* Headers: strict CSP, `nosniff`, `no-referrer`, HSTS, `X-Frame-Options: DENY`, `no-store`.
* Input: validation on every write, ORM only (no raw SQL), JSON errors with no stack traces, size limits.
* Uploads (documents and lawyer photos): extension allow-list, magic-byte check, size limits, random server-side names
  outside the web root, served only with `nosniff`. Lawyer photos are served only for published profiles.
* Audit log of sign-ins, account, role, case, document, billing and **every delete** — readable by the Super Admin only.
No system is literally impenetrable. Keep dependencies updated, use HTTPS, restrict the database to the API host, back up
`defaultdb` and the storage folder, and have the deployment penetration-tested before live client data goes in.

## Endpoints (all under `/api/v1`)
Errors are `{status, error, message, fields?}`. "Admin" = Super Admin only; everyone else listed is any signed-in staff member.

| Method and path | Who | Purpose |
|---|---|---|
| GET `/health`, GET `/auth/session` | public | liveness; `{user}` or `{user:null}` |
| POST `/auth/login`, `/auth/logout` | public / staff | sign in and out |
| GET `/auth/me` | staff | own record with the `admin` flag (no role, no permissions) |
| POST `/auth/change-password` | staff | `currentPassword`, `newPassword` |
| PATCH `/auth/profile` | staff | own `title` and `phone` |
| GET `/users` | staff | directory (roles included only for Admin) |
| POST `/users`; PATCH, DELETE `/users/{id}`; POST `/users/{id}/reset-password` | Admin | create, edit/role/deactivate, delete, reset password |
| POST `/public/service-requests` | public | consultation/contact request, saved as an enquiry and e-mailed to the firm |
| GET `/public/lawyers`, GET `/public/lawyers/{id}/photo` | public | the lawyers and advocates shown on the website (published only) |
| GET, POST `/lawyers`; PATCH, DELETE `/lawyers/{id}`; POST, DELETE `/lawyers/{id}/photo` | Admin | manage lawyers and advocates (fields: name, kind, position, rollNo, qualifications, bio, specialisations, languages, email, phone, whatsapp, showContact, published, sortOrder, userId) |
| GET `/leads`; POST `/leads/{id}/claim`; PATCH `/leads/{id}` (assign: Admin); DELETE | staff / Admin | enquiries (redacted until taken) |
| GET, POST `/clients`; GET, PATCH, DELETE `/clients/{id}`; POST, PATCH, DELETE `/clients/{id}/contacts[/{i}]` | staff (delete: Admin) | clients and the people linked to a company |
| POST `/conflicts/check` | staff | conflict-of-interest search |
| GET, POST `/matters`; GET, PATCH, DELETE `/matters/{id}` | staff (delete: Admin) | cases (PATCH also takes `judges`, `decision`, `parties`, `team`) |
| POST `/matters/{id}/approve` | Admin | clear a conflict review |
| POST `/matters/{id}/grants`, `/notes`; DELETE `/matters/{id}/notes/{i}`; PUT `/matters/{id}/mortgage` | staff (note delete: Admin) | access grants, notes, mortgage particulars |
| GET, POST `/orders`; PATCH, DELETE `/orders/{id}` | team (delete: Admin) | court orders |
| GET, POST `/proceedings`; PATCH, DELETE `/proceedings/{id}` | team (delete: Admin) | case proceedings |
| GET `/case-tracker` | staff | every case in brief: parties, nature, lawyers, judges, billing, documents, orders, decision, proceedings |
| GET, POST `/documents`; PATCH, DELETE `/documents/{id}`; POST `/documents/{id}/versions`; GET `/documents/{id}/versions/{v}/file`; POST `/documents/{id}/advance` | staff | documents (case or client level; `clientId`, `person`) and review flow Draft, In Review, Approved, Signed, Filed |
| GET `/document-templates`; POST `/documents/generate` | staff | generate a .docx from a template; saved as a Draft document |
| GET, POST `/tasks`; PATCH, DELETE `/tasks/{id}`; subtasks and comments | staff (delete: Admin) | tasks |
| GET, POST `/events`; GET, POST `/deadlines`; PATCH, DELETE each | staff (delete: Admin) | calendar and legal deadlines |
| GET, POST `/messages`; DELETE `/messages/{id}`; POST `/matters/{id}/messages/read` | staff (delete: Admin) | case communications |
| GET, POST `/notices`; POST `/notices/read`; DELETE `/notices/{id}` | staff | firm feed: announcements, direct messages, automatic updates |
| GET, POST `/my/notes`; PATCH, DELETE `/my/notes/{id}` | owner only | private notes |
| GET, POST `/invoices`; DELETE `/invoices/{id}`; POST `/invoices/{id}/payments`; GET `/payments`; GET, POST `/expenses`, `/quotes`, `/time-entries`; DELETE each | staff (delete: Admin) | billing |
| GET `/settings`; PUT `/settings` (Admin) | staff / Admin | workflow settings |
| GET `/audit` | Admin | audit log |

## Document generation (research basis)
Seven templates: engagement letter, demand letter, legal opinion, board resolution, letter of authority, minutes of meeting
and general letter. The corporate ones follow the company-secretarial practice of recording decisions of a company's
directors, the persons authorised to act for it, and its meetings (Tanzania Companies Act, 2002, and BRELA filing practice),
and the engagement/opinion/demand letters follow common law-firm case-management templates. A staff member chooses the
client, optionally the individual known through a corporate client (director, secretary, authorised signatory), and fills
a few fields; client, case and person details are merged automatically, blanks print as "[to be completed]", and the
result is stored with the client as a **Draft** for an advocate to check. Nothing generated is legal advice by itself.

## Tests
Real PostgreSQL, 86 tests: `python manage.py test tests`.
