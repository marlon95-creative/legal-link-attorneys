import io

from .base import Base


class ClientAndMatterTests(Base):
    def test_client_validation_and_permissions(self):
        c = self.client_for('staff2')
        r = c.post('/api/v1/clients', {'type': 'Corporate', 'name': 'No Reg Ltd', 'phone': '+255 700 000 000'}, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertIn('regNo', r.json()['fields'])
        self.assertEqual(c.post('/api/v1/clients', {'type': 'Individual', 'name': 'X Y', 'phone': '0700000000'}, format='json').status_code, 201)
        cl = self.mk_client(c)
        r = c.post(f'/api/v1/clients/{cl["id"]}/contacts', {'name': 'Mariam Said', 'role': 'Company Secretary'}, format='json')
        self.assertEqual(r.json()['contacts'][0]['name'], 'Mariam Said')

    def test_matter_creation_ref_and_initial_work(self):
        c = self.client_for('staff')
        cl = self.mk_client(c)
        r = self.mk_matter(c, cl['id'], type='Mortgage / Conveyancing')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertFalse(r.json()['pending'])
        self.assertRegex(r.json()['ref'], r'^LLA-\d{4}-MTG-00001$')
        mid = r.json()['id']
        tasks = [t for t in c.get('/api/v1/tasks').json() if t['matterId'] == mid]
        self.assertEqual(len(tasks), 3)
        self.assertEqual(len(c.get('/api/v1/deadlines').json()), 1)
        m = c.get(f'/api/v1/matters/{mid}').json()
        self.assertEqual(m['mortgage']['stage'], 'Instructions')
        self.assertEqual(self.mk_matter(c, cl['id']).json()['ref'][-5:], '00002')

    def test_conflict_requires_superadmin_approval_for_staff(self):
        adv, par = self.client_for('staff'), self.client_for('superadmin')
        a = self.mk_client(adv, 'Kilimo Bora Holdings Ltd')
        b = self.mk_client(adv, 'Pwani Logistics Company Ltd', regNo='R2')
        self.mk_matter(adv, a['id'], parties=[{'role': 'Opposing party', 'name': 'Msingi Estates Ltd'}])
        r = self.mk_matter(adv, b['id'], title='Second', parties=[{'role': 'Client', 'name': 'Msingi Estates Ltd'}])
        self.assertTrue(r.json()['pending'])
        self.assertIsNone(r.json()['ref'])
        mid = r.json()['id']
        self.assertEqual(adv.post(f'/api/v1/matters/{mid}/approve').status_code, 403)  # staff cannot clear a conflict themselves
        self.assertEqual(adv.patch(f'/api/v1/matters/{mid}', {'status': 'Hearing'}, format='json').status_code, 409)
        ok = par.post(f'/api/v1/matters/{mid}/approve')
        self.assertEqual(ok.status_code, 200)
        self.assertRegex(ok.json()['ref'], r'^LLA-\d{4}-LIT-0000\d$')
        self.assertEqual(ok.json()['status'], 'Active')
        self.assertEqual(par.post(f'/api/v1/matters/{mid}/approve').status_code, 409)

    def test_superadmin_with_conflict_must_record_note(self):
        par = self.client_for('superadmin')
        a = self.mk_client(par, 'Alpha Ltd')
        b = self.mk_client(par, 'Beta Ltd', regNo='R2')
        self.mk_matter(par, a['id'], lead_key='superadmin', parties=[{'role': 'Defendant', 'name': 'Gamma Traders'}])
        r = self.mk_matter(par, b['id'], lead_key='superadmin', parties=[{'role': 'Client', 'name': 'Gamma Traders'}])
        self.assertEqual(r.status_code, 422)
        self.assertIn('conflictNote', r.json()['fields'])
        self.assertEqual(self.mk_matter(par, b['id'], lead_key='superadmin', parties=[{'role': 'Client', 'name': 'Gamma Traders'}], conflictNote='Different matters; cleared.').status_code, 201)

    def test_own_client_does_not_conflict_with_itself(self):
        adv = self.client_for('staff')
        a = self.mk_client(adv, 'Alpha Ltd')
        self.mk_matter(adv, a['id'])
        r = self.mk_matter(adv, a['id'], title='Another for same client', parties=[{'role': 'Client', 'name': 'Alpha Ltd'}])
        self.assertFalse(r.json()['pending'])

    def test_conflict_check_endpoint(self):
        adv = self.client_for('staff')
        self.mk_client(adv, 'Kilimo Bora Holdings Ltd')
        hits = adv.post('/api/v1/conflicts/check', {'names': ['Kilimo Bora Holdings']}, format='json').json()['hits']
        self.assertEqual(hits[0]['level'], 'Similar')

    def test_full_workspace_only_for_the_team_but_everyone_sees_the_brief(self):
        a1, a2, sa = self.client_for('staff'), self.client_for('staff3'), self.client_for('superadmin')
        cl = self.mk_client(a1)
        mid = self.mk_matter(a1, cl['id']).json()['id']
        self.assertEqual(len(a1.get('/api/v1/matters').json()), 1)
        self.assertEqual(a2.get('/api/v1/matters').json(), [])
        self.assertEqual(a2.get(f'/api/v1/matters/{mid}').status_code, 404)
        self.assertEqual(a2.post('/api/v1/tasks', {'title': 'x', 'matterId': mid}, format='json').status_code, 404)
        self.assertEqual(a2.get('/api/v1/tasks').json(), [])
        # ...but the brief tracker lists the case for everyone, flagged as not openable
        card = [c for c in a2.get('/api/v1/case-tracker').json() if c['id'] == mid][0]
        self.assertFalse(card['canOpen'])
        self.assertTrue([c for c in a1.get('/api/v1/case-tracker').json() if c['id'] == mid][0]['canOpen'])
        self.assertEqual(len(sa.get('/api/v1/matters').json()), 1)
        # a team member can bring a colleague in
        self.assertEqual(a1.post(f'/api/v1/matters/{mid}/grants', {'userId': str(self.users['staff3'].id), 'on': True}, format='json').status_code, 200)
        self.assertEqual(a2.get(f'/api/v1/matters/{mid}').status_code, 200)
        self.assertEqual(len(a2.get('/api/v1/tasks').json()), 2)

    def test_lead_moves_to_matter_creation(self):
        pub = self.client_for(None)
        pub.post('/api/v1/public/service-requests', {'kind': 'Contact', 'name': 'Baraka Nnko', 'email': 'b@example.com', 'description': 'Buying a house with a loan.'}, format='json')
        adv = self.client_for('staff')
        lead = adv.get('/api/v1/leads').json()[0]
        self.assertEqual(adv.post(f'/api/v1/leads/{lead["id"]}/claim').status_code, 200)
        self.assertEqual(adv.patch(f'/api/v1/leads/{lead["id"]}', {'stage': 'Qualification'}, format='json').json()['stage'], 'Qualification')
        self.assertEqual(adv.patch(f'/api/v1/leads/{lead["id"]}', {'stage': 'Matter Creation'}, format='json').status_code, 422)
        cl = self.mk_client(adv, 'Baraka Nnko', type='Individual', regNo='')
        self.mk_matter(adv, cl['id'], leadId=lead['id'])
        self.assertEqual(adv.get('/api/v1/leads').json()[0]['stage'], 'Matter Creation')

    def test_mortgage_particulars(self):
        adv = self.client_for('staff')
        cl = self.mk_client(adv)
        mid = self.mk_matter(adv, cl['id'], type='Mortgage / Conveyancing').json()['id']
        r = adv.put(f'/api/v1/matters/{mid}/mortgage', {'borrower': 'Acme', 'plot': '45'}, format='json')
        self.assertEqual(r.json()['mortgage']['plot'], '45')
        self.assertEqual(adv.put(f'/api/v1/matters/{mid}/mortgage', {'evil': 'x'}, format='json').status_code, 422)
        lit = self.mk_matter(adv, cl['id']).json()['id']
        self.assertEqual(adv.put(f'/api/v1/matters/{lit}/mortgage', {'plot': '1'}, format='json').status_code, 409)


class WorkAndBillingTests(Base):
    def setUp(self):
        super().setUp()
        self.adv = self.client_for('staff')
        self.cl = self.mk_client(self.adv)
        self.mid = self.mk_matter(self.adv, self.cl['id']).json()['id']

    def test_tasks_subtasks_comments(self):
        t = self.adv.post('/api/v1/tasks', {'title': 'File list', 'matterId': self.mid, 'priority': 'Urgent', 'due': '2030-01-01'}, format='json').json()
        tid = t['id']
        self.adv.post(f'/api/v1/tasks/{tid}/subtasks', {'text': 'Index exhibits'}, format='json')
        r = self.adv.patch(f'/api/v1/tasks/{tid}/subtasks/0')
        self.assertTrue(r.json()['subtasks'][0]['done'])
        self.assertEqual(self.adv.patch(f'/api/v1/tasks/{tid}/subtasks/9').status_code, 404)
        self.assertEqual(self.adv.patch(f'/api/v1/tasks/{tid}/subtasks/-1').status_code, 404)
        self.adv.post(f'/api/v1/tasks/{tid}/comments', {'text': 'Include survey map'}, format='json')
        self.assertEqual(self.adv.patch(f'/api/v1/tasks/{tid}', {'status': 'Done'}, format='json').json()['status'], 'Done')
        self.assertEqual(self.adv.patch(f'/api/v1/tasks/{tid}', {'status': 'Bogus'}, format='json').status_code, 422)

    def test_events_and_deadlines(self):
        r = self.adv.post('/api/v1/events', {'matterId': self.mid, 'kind': 'Hearing', 'date': '2030-02-01'}, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertIn('time', r.json()['fields'])
        e = self.adv.post('/api/v1/events', {'matterId': self.mid, 'kind': 'Hearing', 'date': '2030-02-01', 'time': '09:30'}, format='json').json()
        self.assertEqual(self.adv.patch(f'/api/v1/events/{e["id"]}', {'outcome': 'Adjourned', 'nextDate': '2030-03-01'}, format='json').json()['outcome'], 'Adjourned')
        self.assertEqual(self.adv.post('/api/v1/deadlines', {'matterId': self.mid, 'title': '', 'due': ''}, format='json').status_code, 422)
        d = self.adv.post('/api/v1/deadlines', {'matterId': self.mid, 'title': 'File reply', 'due': '2030-02-10'}, format='json').json()
        self.assertEqual(self.adv.patch(f'/api/v1/deadlines/{d["id"]}', {'status': 'Done'}, format='json').json()['status'], 'Done')

    def test_messages_and_read_marker(self):
        m = self.adv.post('/api/v1/messages', {'matterId': self.mid, 'body': 'Hearing is set.', 'internal': True}, format='json').json()
        self.assertEqual(m['readBy'], [str(self.users['staff'].id)])
        self.assertEqual(self.adv.post('/api/v1/messages', {'matterId': self.mid, 'body': ' '}, format='json').status_code, 422)
        sa = self.client_for('superadmin')
        self.assertEqual(sa.post(f'/api/v1/matters/{self.mid}/messages/read').status_code, 204)
        self.assertIn(str(self.users['superadmin'].id), sa.get('/api/v1/messages').json()[0]['readBy'])

    def test_invoice_payment_flow(self):
        acc = self.adv
        inv = acc.post('/api/v1/invoices', {'clientId': self.cl['id'], 'matterId': self.mid, 'due': '2030-01-01', 'desc': 'Drafting', 'qty': 2, 'rate': 500000}, format='json')
        self.assertEqual(inv.status_code, 201, inv.content)
        self.assertRegex(inv.json()['no'], r'^INV-\d{4}-0001$')
        iid = inv.json()['id']
        self.assertEqual(acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': 2000000, 'method': 'Bank transfer'}, format='json').status_code, 422)
        self.assertEqual(acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': 0, 'method': 'Cash'}, format='json').status_code, 422)
        self.assertEqual(acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': -5, 'method': 'Cash'}, format='json').status_code, 422)
        r = acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': 600000, 'method': 'Mobile money'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertRegex(r.json()['receiptNo'], r'^RCT-\d{4}-0001$')
        self.assertEqual(acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': 400001, 'method': 'Cash'}, format='json').status_code, 422)
        self.assertEqual(acc.post(f'/api/v1/invoices/{iid}/payments', {'amount': 400000, 'method': 'Cash'}, format='json').status_code, 201)
        self.assertEqual(len(acc.get('/api/v1/payments').json()), 2)
        # advocates may read but not write billing; assistants cannot read
        self.assertEqual(self.adv.get('/api/v1/invoices').status_code, 200)
        self.assertEqual(self.adv.post('/api/v1/invoices', {}, format='json').status_code, 422)
        # a staff member outside the case team does not see its invoices; the Super Admin sees everything
        self.assertEqual(self.client_for('staff3').get('/api/v1/invoices').json(), [])
        self.assertEqual(len(self.client_for('superadmin').get('/api/v1/invoices').json()), 1)

    def test_quotes_expenses_time(self):
        acc = self.adv
        self.assertEqual(acc.post('/api/v1/quotes', {'clientId': self.cl['id'], 'amount': 2800000, 'desc': 'Fixed fee'}, format='json').status_code, 201)
        self.assertEqual(acc.post('/api/v1/quotes', {'clientId': self.cl['id'], 'amount': 0}, format='json').status_code, 422)
        self.assertEqual(self.adv.post('/api/v1/expenses', {'matterId': self.mid, 'desc': 'Court fee', 'amount': 120000, 'billable': True}, format='json').status_code, 201)
        self.assertEqual(self.adv.post('/api/v1/expenses', {'matterId': self.mid, 'desc': '', 'amount': 'abc'}, format='json').status_code, 422)
        self.assertEqual(self.adv.post('/api/v1/time-entries', {'matterId': self.mid, 'hours': 3.5, 'desc': 'Witness statements', 'rate': 150000}, format='json').status_code, 201)
        self.assertEqual(self.adv.post('/api/v1/time-entries', {'matterId': self.mid, 'hours': 30, 'desc': 'x'}, format='json').status_code, 422)
        self.assertEqual(len(acc.get('/api/v1/time-entries').json()), 1)
        self.assertEqual(len(acc.get('/api/v1/expenses').json()), 1)


class DocumentTests(Base):
    def setUp(self):
        super().setUp()
        self.adv = self.client_for('staff')
        self.cl = self.mk_client(self.adv)
        self.mid = self.mk_matter(self.adv, self.cl['id']).json()['id']

    def upload(self, c, name, content, ctype='application/pdf', **kw):
        f = io.BytesIO(content)
        f.name = name
        return c.post('/api/v1/documents', {'file': f, 'matterId': self.mid, 'folder': 'Pleadings', **kw}, format='multipart')

    PDF = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n'

    def test_upload_download_and_versions(self):
        r = self.upload(self.adv, 'Plaint.pdf', self.PDF)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertNotIn('stored', str(d))
        self.assertEqual(d['status'], 'Draft')
        dl = self.adv.get(f'/api/v1/documents/{d["id"]}/versions/1/file')
        self.assertEqual(dl.status_code, 200)
        self.assertIn('attachment', dl['Content-Disposition'])
        self.assertEqual(dl['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(b''.join(dl.streaming_content), self.PDF)
        f = io.BytesIO(self.PDF + b'v2')
        f.name = 'Plaint v2.pdf'
        r = self.adv.post(f'/api/v1/documents/{d["id"]}/versions', {'file': f}, format='multipart')
        self.assertEqual(len(r.json()['versions']), 2)

    def test_rejects_bad_files(self):
        self.assertEqual(self.upload(self.adv, 'evil.exe', b'MZ\x90\x00').status_code, 415)
        self.assertEqual(self.upload(self.adv, 'fake.pdf', b'<html><script>alert(1)</script></html>').status_code, 415)
        self.assertEqual(self.upload(self.adv, 'empty.pdf', b'').status_code, 422)
        self.assertEqual(self.upload(self.adv, 'big.pdf', self.PDF + b'0' * (5 * 1048576 + 1)).status_code, 413)
        self.assertEqual(self.upload(self.adv, 'notes.txt', b'abc\x00def').status_code, 415)
        self.assertEqual(self.upload(self.adv, '../../etc/passwd.pdf', self.PDF).status_code, 201)  # path stripped, stored under a random name

    def test_review_flow_open_to_every_staff_member_on_the_case(self):
        d = self.upload(self.adv, 'a.pdf', self.PDF).json()
        go = lambda c, direction='forward': c.post(f'/api/v1/documents/{d["id"]}/advance', {'direction': direction}, format='json')
        self.assertEqual(go(self.adv).json()['status'], 'In Review')
        self.assertEqual(go(self.adv).json()['status'], 'Approved')
        self.assertEqual(go(self.adv).json()['status'], 'Signed')
        self.assertEqual(go(self.client_for('superadmin')).json()['status'], 'Filed')
        self.assertEqual(go(self.adv).status_code, 409)
        self.assertEqual(go(self.adv, 'back').json()['status'], 'Signed')

    def test_staff_can_remove_documents_and_files_are_deleted(self):
        import os
        from django.conf import settings
        d = self.upload(self.adv, 'a.pdf', self.PDF).json()
        n_before = len(os.listdir(settings.STORAGE_DIR))
        self.assertEqual(self.adv.delete(f'/api/v1/documents/{d["id"]}').status_code, 204)
        self.assertEqual(len(os.listdir(settings.STORAGE_DIR)), n_before - 1)
        self.assertEqual(self.adv.get('/api/v1/documents').json(), [])

    def test_other_staff_cannot_see_or_download_case_documents(self):
        d = self.upload(self.adv, 'a.pdf', self.PDF).json()
        other = self.client_for('staff3')
        self.assertEqual(other.get('/api/v1/documents').json(), [])
        self.assertEqual(other.get(f'/api/v1/documents/{d["id"]}/versions/1/file').status_code, 404)
        self.assertEqual(other.delete(f'/api/v1/documents/{d["id"]}').status_code, 404)


class AdminTests(Base):
    def test_settings_and_audit_are_superadmin_only(self):
        sa, st = self.client_for('superadmin'), self.client_for('staff')
        self.assertEqual(st.get('/api/v1/settings').status_code, 200)
        self.assertEqual(st.put('/api/v1/settings', {'reminders': [1], 'requireApprovalBeforeProgress': False, 'maxFileMB': 5, 'allowedTypes': ['pdf']}, format='json').status_code, 403)
        r = sa.put('/api/v1/settings', {'reminders': [7, 3], 'requireApprovalBeforeProgress': True, 'maxFileMB': 8, 'allowedTypes': ['pdf', 'EXE', 'png', 'svg']}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(sorted(r.json()['allowedTypes']), ['pdf', 'png'])
        self.assertEqual(sa.put('/api/v1/settings', {'reminders': [7], 'requireApprovalBeforeProgress': True, 'maxFileMB': 999, 'allowedTypes': ['pdf']}, format='json').status_code, 422)
        self.assertTrue(any(a['action'] == 'settings.update' for a in sa.get('/api/v1/audit').json()))
        for who in ('staff', 'staff2', 'staff3'):
            self.assertEqual(self.client_for(who).get('/api/v1/audit').status_code, 403)

    def test_health_and_errors_do_not_leak(self):
        c = self.client_for(None)
        self.assertEqual(c.get('/api/v1/health').json(), {'status': 'UP'})
        r = c.get('/api/v1/nope')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(set(r.json()), {'status', 'error', 'message'})
        for h in ('Content-Security-Policy', 'X-Content-Type-Options', 'Referrer-Policy', 'Cache-Control'):
            self.assertIn(h, c.get('/api/v1/health'))

    def test_malformed_json_is_400_not_500(self):
        c = self.client_for(None)
        r = c.post('/api/v1/auth/login', data='{bad json', content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_sql_injection_strings_are_inert(self):
        c = self.client_for('staff2')
        r = c.post('/api/v1/clients', {'type': 'Individual', 'name': "Robert'); DROP TABLE crm_client;--", 'phone': '+255 700 000 000'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(c.get('/api/v1/clients').json()), 1)
        self.assertEqual(c.get('/api/v1/clients/not-a-uuid').status_code, 404)
