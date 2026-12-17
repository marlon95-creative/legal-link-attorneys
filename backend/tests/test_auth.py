from django.core import mail

from accounts.models import User

from .base import PW, Base


class AuthTests(Base):
    def test_login_sets_httponly_strict_cookie_and_hides_token(self):
        c = self.client_for(None)
        r = c.post('/api/v1/auth/login', {'email': 'staff@firm.test', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('token', r.json())
        ck = r.cookies['lla_session']
        self.assertTrue(ck['httponly'])
        self.assertEqual(ck['samesite'], 'Strict')
        u = r.json()['user']
        self.assertNotIn('permissions', u)  # staff never learn what their permissions are
        self.assertNotIn('role', u)
        self.assertFalse(u['admin'])
        self.assertNotIn('password', str(r.json()))

    def test_bad_credentials_are_generic(self):
        c = self.client_for(None)
        a = c.post('/api/v1/auth/login', {'email': 'staff@firm.test', 'password': 'wrong'}, format='json')
        b = c.post('/api/v1/auth/login', {'email': 'nobody@firm.test', 'password': 'wrong'}, format='json')
        self.assertEqual((a.status_code, b.status_code), (401, 401))
        self.assertEqual(a.json()['message'], b.json()['message'])

    def test_lockout_after_five_failures_even_for_correct_password(self):
        c = self.client_for(None)
        for _ in range(5):
            c.post('/api/v1/auth/login', {'email': 'staff@firm.test', 'password': 'wrong'}, format='json')
        r = c.post('/api/v1/auth/login', {'email': 'staff@firm.test', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 423)

    def test_lockout_is_uniform_for_unknown_email(self):
        c = self.client_for(None)
        for _ in range(5):
            c.post('/api/v1/auth/login', {'email': 'ghost@firm.test', 'password': 'x'}, format='json')
        self.assertEqual(c.post('/api/v1/auth/login', {'email': 'ghost@firm.test', 'password': 'x'}, format='json').status_code, 423)

    def test_whole_office_can_sign_in_together_but_guessing_is_throttled(self):
        for key in ('staff', 'staff2', 'staff3', 'superadmin') * 5:  # 20 successful sign-ins from one address in a row
            self.assertEqual(self.client_for(None).post('/api/v1/auth/login', {'email': self.users[key].email, 'password': PW}, format='json').status_code, 200)
        c = self.client_for(None)
        codes = [c.post('/api/v1/auth/login', {'email': f'u{i}@x.test', 'password': 'x'}, format='json').status_code for i in range(45)]
        self.assertIn(429, codes)

    def test_csrf_header_required_for_writes(self):
        from rest_framework.test import APIClient
        c = APIClient()
        r = c.post('/api/v1/auth/login', {'email': 'staff@firm.test', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()['error'], 'CSRF_HEADER_MISSING')

    def test_unauthenticated_requests_get_401(self):
        c = self.client_for(None)
        for path in ('/api/v1/auth/me', '/api/v1/clients', '/api/v1/matters', '/api/v1/users', '/api/v1/invoices', '/api/v1/audit', '/api/v1/settings'):
            self.assertEqual(c.get(path).status_code, 401, path)

    def test_session_probe_is_always_200(self):
        c = self.client_for(None)
        r = c.get('/api/v1/auth/session')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()['user'])
        c.cookies['lla_session'] = 'abc.def.ghi'
        r = c.get('/api/v1/auth/session')
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()['user'])
        c2 = self.client_for('staff')
        r = c2.get('/api/v1/auth/session')
        self.assertFalse(r.json()['user']['admin'])
        self.assertNotIn('permissions', r.json()['user'])
        self.assertTrue(self.client_for('superadmin').get('/api/v1/auth/session').json()['user']['admin'])

    def test_tampered_or_foreign_token_rejected(self):
        c = self.client_for(None)
        c.cookies['lla_session'] = 'abc.def.ghi'
        self.assertEqual(c.get('/api/v1/auth/me').status_code, 401)
        import jwt
        forged = jwt.encode({'sub': str(self.users['superadmin'].id), 'tv': 1, 'exp': 9999999999, 'oat': 9999999999}, 'a-different-secret-key-that-is-long-enough', algorithm='HS256')
        c.cookies['lla_session'] = forged
        self.assertEqual(c.get('/api/v1/auth/me').status_code, 401)
        none_alg = jwt.encode({'sub': str(self.users['superadmin'].id), 'tv': 1, 'exp': 9999999999, 'oat': 9999999999}, None, algorithm='none')
        c.cookies['lla_session'] = none_alg
        self.assertEqual(c.get('/api/v1/auth/me').status_code, 401)

    def test_logout_clears_cookie(self):
        c = self.client_for('staff')
        r = c.post('/api/v1/auth/logout')
        self.assertEqual(r.status_code, 204)
        self.assertEqual(r.cookies['lla_session'].value, '')

    def test_change_password_policy_and_session_rotation(self):
        c = self.client_for('staff2')
        r = c.post('/api/v1/auth/change-password', {'currentPassword': PW, 'newPassword': 'short'}, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertIn('newPassword', r.json()['fields'])
        r = c.post('/api/v1/auth/change-password', {'currentPassword': 'nope', 'newPassword': 'An0ther!Strong#Pw'}, format='json')
        self.assertEqual(r.status_code, 422)
        r = c.post('/api/v1/auth/change-password', {'currentPassword': PW, 'newPassword': 'An0ther!Strong#Pw'}, format='json')
        self.assertEqual(r.status_code, 204)
        self.assertEqual(c.get('/api/v1/auth/me').status_code, 200)  # re-issued cookie
        old = self.client_for(None)
        self.assertEqual(old.post('/api/v1/auth/login', {'email': 'staff2@firm.test', 'password': PW}, format='json').status_code, 401)

    def test_old_session_dies_after_password_change(self):
        a = self.client_for('staff3')
        b = self.client_for('staff3')
        a.post('/api/v1/auth/change-password', {'currentPassword': PW, 'newPassword': 'An0ther!Strong#Pw'}, format='json')
        self.assertEqual(b.get('/api/v1/auth/me').status_code, 401)

    def test_must_change_password_blocks_everything_else(self):
        User.objects.create_user('new@firm.test', 'New Starter', 'staff', PW, must_change_password=True)
        c = self.client_for(None)
        c.post('/api/v1/auth/login', {'email': 'new@firm.test', 'password': PW}, format='json')
        self.assertEqual(c.get('/api/v1/auth/me').status_code, 200)
        r = c.get('/api/v1/clients')
        self.assertEqual((r.status_code, r.json()['error']), (403, 'PASSWORD_CHANGE_REQUIRED'))
        c.post('/api/v1/auth/change-password', {'currentPassword': PW, 'newPassword': 'An0ther!Strong#Pw'}, format='json')
        self.assertEqual(c.get('/api/v1/clients').status_code, 200)

    def test_no_public_registration_or_client_accounts(self):
        c = self.client_for(None)
        for path in ('/api/v1/auth/register', '/api/v1/register', '/api/v1/users/register', '/api/v1/auth/signup'):
            self.assertIn(c.post(path, {'email': 'x@y.test', 'password': PW}, format='json').status_code, (401, 404, 405), path)
        self.assertEqual(c.post('/api/v1/users', {'name': 'Evil', 'email': 'e@y.test', 'role': 'superadmin', 'password': PW}, format='json').status_code, 401)


class UserAdminTests(Base):
    def new_user(self, c, **kw):
        body = {'name': 'Rehema Lawyer', 'email': 'rehema@firm.test', 'role': 'staff', 'password': 'Temp!Passw0rd#9', **kw}
        return c.post('/api/v1/users', body, format='json')

    def test_only_superadmin_can_create_users(self):
        for role in ('staff', 'staff2', 'staff3'):
            self.assertEqual(self.new_user(self.client_for(role)).status_code, 403, role)
        r = self.new_user(self.client_for('superadmin'))
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.json()['mustChangePassword'])
        self.assertNotIn('password', r.json())

    def test_cannot_create_client_role_or_invalid(self):
        c = self.client_for('superadmin')
        self.assertEqual(self.new_user(c, role='client').status_code, 422)
        self.assertEqual(self.new_user(c, role='partner').status_code, 422)  # the old roles no longer exist
        self.assertEqual(self.new_user(c, role='superuser').status_code, 422)
        self.assertEqual(self.new_user(c, password='weak').status_code, 422)
        self.assertEqual(self.new_user(c, email='not-an-email').status_code, 422)
        self.assertEqual(self.new_user(c, email='staff@firm.test').status_code, 422)  # duplicate
        self.assertEqual(self.new_user(c, email='rehema@firm.test', password='Rehema!Passw0rd1').status_code, 422)  # contains e-mail name

    def test_superadmin_resets_password_and_kills_sessions(self):
        sa = self.client_for('superadmin')
        victim = self.client_for('staff2')
        uid = self.users['staff2'].id
        r = sa.post(f'/api/v1/users/{uid}/reset-password', {'newPassword': 'Reset!Passw0rd#7'}, format='json')
        self.assertEqual(r.status_code, 204)
        self.assertEqual(victim.get('/api/v1/auth/me').status_code, 401)
        c = self.client_for(None)
        self.assertEqual(c.post('/api/v1/auth/login', {'email': 'staff2@firm.test', 'password': PW}, format='json').status_code, 401)
        r = c.post('/api/v1/auth/login', {'email': 'staff2@firm.test', 'password': 'Reset!Passw0rd#7'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['user']['mustChangePassword'])

    def test_reset_clears_lockout(self):
        c = self.client_for(None)
        for _ in range(5):
            c.post('/api/v1/auth/login', {'email': 'staff2@firm.test', 'password': 'bad'}, format='json')
        self.client_for('superadmin').post(f'/api/v1/users/{self.users["staff2"].id}/reset-password', {'newPassword': 'Reset!Passw0rd#7'}, format='json')
        self.assertEqual(c.post('/api/v1/auth/login', {'email': 'staff2@firm.test', 'password': 'Reset!Passw0rd#7'}, format='json').status_code, 200)

    def test_non_superadmin_cannot_reset_or_edit(self):
        p = self.client_for('staff')
        uid = self.users['staff2'].id
        self.assertEqual(p.post(f'/api/v1/users/{uid}/reset-password', {'newPassword': 'Reset!Passw0rd#7'}, format='json').status_code, 403)
        self.assertEqual(p.patch(f'/api/v1/users/{uid}', {'role': 'superadmin'}, format='json').status_code, 403)

    def test_cannot_demote_self_or_last_superadmin(self):
        sa = self.client_for('superadmin')
        me = self.users['superadmin'].id
        self.assertEqual(sa.patch(f'/api/v1/users/{me}', {'active': False}, format='json').status_code, 409)
        self.assertEqual(sa.patch(f'/api/v1/users/{me}', {'role': 'staff'}, format='json').status_code, 409)

    def test_deactivated_user_loses_access_immediately(self):
        adv = self.client_for('staff2')
        self.client_for('superadmin').patch(f'/api/v1/users/{self.users["staff2"].id}', {'active': False}, format='json')
        self.assertEqual(adv.get('/api/v1/clients').status_code, 401)

    def test_directory_hides_details_from_non_admins(self):
        r = self.client_for('staff3').get('/api/v1/users').json()
        self.assertTrue(r)
        self.assertNotIn('role', r[0])
        self.assertNotIn('mustChangePassword', r[0])
        self.assertNotIn('lastLoginAt', r[0])
        self.assertIn('role', self.client_for('superadmin').get('/api/v1/users').json()[0])

    def test_role_change_takes_effect_immediately(self):
        c = self.client_for('staff2')
        self.assertEqual(c.get('/api/v1/audit').status_code, 403)
        self.client_for('superadmin').patch(f'/api/v1/users/{self.users["staff2"].id}', {'role': 'superadmin'}, format='json')
        self.assertEqual(c.get('/api/v1/audit').status_code, 200)

    def test_staff_edit_only_their_own_title_and_it_changes_no_access(self):
        c = self.client_for('staff')
        r = c.patch('/api/v1/auth/profile', {'title': 'Senior Partner', 'phone': '+255 700 123 456'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['user']['title'], 'Senior Partner')
        self.assertEqual(c.get('/api/v1/audit').status_code, 403)  # a grand title grants nothing
        self.assertEqual(c.patch('/api/v1/auth/profile', {'phone': 'abc'}, format='json').status_code, 422)
        self.assertEqual(c.patch('/api/v1/auth/profile', {'role': 'superadmin', 'title': 'x'}, format='json').json()['user']['admin'], False)
        sa = self.client_for('superadmin')
        self.assertEqual(sa.patch(f'/api/v1/users/{self.users["staff2"].id}', {'title': 'Head of Litigation'}, format='json').json()['title'], 'Head of Litigation')
        self.assertEqual(c.patch(f'/api/v1/users/{self.users["staff2"].id}', {'title': 'x'}, format='json').status_code, 403)

    def test_superadmin_can_delete_staff_but_not_self_or_last_admin(self):
        sa = self.client_for('superadmin')
        r = self.new_user(sa)
        uid = r.json()['id']
        self.assertEqual(self.client_for('staff').delete(f'/api/v1/users/{uid}').status_code, 403)
        self.assertEqual(sa.delete(f'/api/v1/users/{uid}').status_code, 204)
        self.assertFalse(User.objects.filter(pk=uid).exists())
        self.assertEqual(sa.delete(f'/api/v1/users/{self.users["superadmin"].id}').status_code, 409)
        self.assertEqual(sa.delete('/api/v1/users/not-a-uuid').status_code, 404)

    def test_deleting_staff_keeps_their_work(self):
        sa, st = self.client_for('superadmin'), self.client_for('staff2')
        cl = self.mk_client(st)
        mid = self.mk_matter(st, cl['id'], lead_key='staff2').json()['id']
        st.post('/api/v1/messages', {'matterId': mid, 'body': 'hello'}, format='json')
        st.post('/api/v1/time-entries', {'matterId': mid, 'hours': 1, 'desc': 'work'}, format='json')
        self.assertEqual(sa.delete(f'/api/v1/users/{self.users["staff2"].id}').status_code, 204)
        self.assertEqual(sa.get('/api/v1/messages').json()[0]['authorId'], None)
        self.assertEqual(len(sa.get('/api/v1/time-entries').json()), 1)

    def test_bootstrap_admin_command(self):
        from django.core.management import call_command
        from django.test import override_settings
        User.objects.all().delete()
        with override_settings(BOOTSTRAP_ADMIN_EMAIL='boss@firm.test', BOOTSTRAP_ADMIN_PASSWORD='Firm!Passw0rd#42'):
            call_command('bootstrap_admin')
        u = User.objects.get(email='boss@firm.test')
        self.assertEqual((u.role, u.must_change_password), ('superadmin', True))
        with override_settings(BOOTSTRAP_ADMIN_EMAIL='x@firm.test', BOOTSTRAP_ADMIN_PASSWORD='Firm!Passw0rd#42'):
            call_command('bootstrap_admin')  # no-op when users exist
        self.assertEqual(User.objects.count(), 1)


class ServiceRequestTests(Base):
    payload = {'kind': 'Consultation', 'name': 'Zawadi Mollel', 'email': 'zawadi@example.com', 'phone': '+255 700 000 505', 'service': 'Land & Property',
               'description': 'I need advice about renewing a lease.'}

    def test_public_request_creates_lead_and_emails_firm(self):
        c = self.client_for(None)
        r = c.post('/api/v1/public/service-requests', self.payload, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['reference'], 'ENQ-0001')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['legallinkattorneys@gmail.com'])
        self.assertIn('ENQ-0001', mail.outbox[0].subject)
        leads = self.client_for('superadmin').get('/api/v1/leads').json()
        self.assertEqual(leads[0]['stage'], 'Enquiry')
        self.assertEqual(leads[0]['source'], 'Website')

    def test_validation(self):
        c = self.client_for(None)
        r = c.post('/api/v1/public/service-requests', {'kind': 'Consultation', 'name': 'A', 'email': 'bad', 'description': 'short'}, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertEqual({'name', 'email', 'description', 'service', 'phone'} - set(r.json()['fields']), set())

    def test_header_injection_is_neutralised(self):
        c = self.client_for(None)
        c.post('/api/v1/public/service-requests', {**self.payload, 'name': 'Eve\r\nBcc: spam@evil.test', 'service': 'X\nBcc: a@b.test'}, format='json')
        m = mail.outbox[0]
        self.assertNotIn('\n', m.subject)
        self.assertEqual(m.bcc, [])

    def test_honeypot_discards(self):
        c = self.client_for(None)
        r = c.post('/api/v1/public/service-requests', {**self.payload, 'website': 'http://spam.test'}, format='json')
        self.assertEqual((r.status_code, r.json()['reference']), (201, 'ENQ-0000'))
        self.assertEqual(len(mail.outbox), 0)

    def test_rate_limited(self):
        c = self.client_for(None)
        codes = [c.post('/api/v1/public/service-requests', self.payload, format='json').status_code for _ in range(7)]
        self.assertEqual(codes[:5], [201] * 5)
        self.assertIn(429, codes[5:])

    def test_past_date_rejected(self):
        r = self.client_for(None).post('/api/v1/public/service-requests', {**self.payload, 'prefDate': '2020-01-01'}, format='json')
        self.assertEqual(r.status_code, 422)
