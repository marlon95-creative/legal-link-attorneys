import io
import os
import struct
import zlib

from django.conf import settings

from .base import Base

PDF = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n'


def png_bytes():
    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00')) + chunk(b'IEND', b'')


class CaseTrackerTests(Base):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.sa = self.client_for('staff'), self.client_for('staff2'), self.client_for('superadmin')
        self.cl = self.mk_client(self.a, 'Mwanga Holdings Ltd')
        self.mid = self.mk_matter(self.a, self.cl['id'], title='Mwanga v. Tanga Estates', court='High Court, Dar es Salaam',
                                  parties=[{'role': 'Respondent', 'name': 'Tanga Estates Ltd'}]).json()['id']

    def test_card_has_every_section_in_the_requested_order(self):
        card = [c for c in self.b.get('/api/v1/case-tracker').json() if c['id'] == self.mid][0]
        keys = [k for k in card if k in ('parties', 'nature', 'lawyers', 'judges', 'billing', 'documents', 'orders', 'decision', 'proceedings')]
        self.assertEqual(keys, ['parties', 'nature', 'lawyers', 'judges', 'billing', 'documents', 'orders', 'decision', 'proceedings'])
        self.assertEqual([p['name'] for p in card['parties']], ['Mwanga Holdings Ltd', 'Tanga Estates Ltd'])
        self.assertEqual(card['nature']['type'], 'Litigation')
        self.assertEqual(card['lawyers'][0]['name'], 'Staff Person')

    def test_judges_orders_decision_and_proceedings_flow_into_the_card(self):
        r = self.a.patch(f'/api/v1/matters/{self.mid}', {'judges': [{'name': 'Hon. A. Kileo', 'role': 'Judge'}, {'name': ' ', 'role': 'x'}],
                                                           'decision': {'outcome': 'Judgment for client', 'text': 'Claim allowed with costs.', 'date': '2030-05-01'}}, format='json')
        self.assertEqual(r.status_code, 200, r.content)
        o = self.a.post('/api/v1/orders', {'matterId': self.mid, 'date': '2030-03-01', 'title': 'Defendant to file defence within 14 days', 'issuedBy': 'Hon. A. Kileo'}, format='json')
        self.assertEqual(o.status_code, 201, o.content)
        p = self.a.post('/api/v1/proceedings', {'matterId': self.mid, 'date': '2030-03-01', 'stage': 'Mention', 'summary': 'Parties appeared; directions given.', 'nextDate': '2030-04-01'}, format='json')
        self.assertEqual(p.status_code, 201, p.content)
        self.a.post('/api/v1/events', {'matterId': self.mid, 'kind': 'Hearing', 'date': '2030-04-01', 'time': '09:00', 'judge': 'Hon. B. Massawe'}, format='json')
        card = [c for c in self.b.get('/api/v1/case-tracker').json() if c['id'] == self.mid][0]
        self.assertEqual([j['name'] for j in card['judges']], ['Hon. A. Kileo', 'Hon. B. Massawe'])
        self.assertEqual(card['orders'][0]['title'], 'Defendant to file defence within 14 days')
        self.assertEqual(card['decision']['outcome'], 'Judgment for client')
        self.assertEqual(card['proceedings'][0]['stage'], 'Mention')
        self.assertEqual(card['nextHearing']['date'], '2030-04-01')

    def test_billing_and_documents_are_summarised(self):
        inv = self.a.post('/api/v1/invoices', {'clientId': self.cl['id'], 'matterId': self.mid, 'due': '2030-01-01', 'desc': 'Fee', 'qty': 1, 'rate': 1000000}, format='json').json()
        self.a.post(f'/api/v1/invoices/{inv["id"]}/payments', {'amount': 250000, 'method': 'Cash'}, format='json')
        f = io.BytesIO(PDF); f.name = 'Plaint.pdf'
        self.a.post('/api/v1/documents', {'file': f, 'matterId': self.mid, 'folder': 'Pleadings'}, format='multipart')
        card = [c for c in self.b.get('/api/v1/case-tracker').json() if c['id'] == self.mid][0]
        self.assertEqual((card['billing']['billed'], card['billing']['paid'], card['billing']['balance']), (1000000, 250000, 750000))
        self.assertEqual(card['documents'][0]['name'], 'Plaint')
        self.assertNotIn('stored', str(card))

    def test_only_the_case_team_can_edit_orders_and_proceedings(self):
        self.assertEqual(self.b.post('/api/v1/orders', {'matterId': self.mid, 'date': '2030-03-01', 'title': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.b.post('/api/v1/proceedings', {'matterId': self.mid, 'date': '2030-03-01', 'stage': 's', 'summary': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.a.post('/api/v1/orders', {'matterId': self.mid, 'date': '', 'title': ''}, format='json').status_code, 422)

    def test_staff_cannot_delete_but_superadmin_can(self):
        o = self.a.post('/api/v1/orders', {'matterId': self.mid, 'date': '2030-03-01', 'title': 'Order'}, format='json').json()
        p = self.a.post('/api/v1/proceedings', {'matterId': self.mid, 'date': '2030-03-01', 'stage': 'Mention', 'summary': 'x'}, format='json').json()
        self.assertEqual(self.a.delete(f'/api/v1/orders/{o["id"]}').status_code, 403)
        self.assertEqual(self.a.delete(f'/api/v1/proceedings/{p["id"]}').status_code, 403)
        self.assertEqual(self.sa.delete(f'/api/v1/orders/{o["id"]}').status_code, 204)
        self.assertEqual(self.sa.delete(f'/api/v1/proceedings/{p["id"]}').status_code, 204)

    def test_tracker_requires_sign_in(self):
        self.assertEqual(self.client_for(None).get('/api/v1/case-tracker').status_code, 401)


class EnquiryPrivacyTests(Base):
    pay = {'kind': 'Consultation', 'name': 'Zawadi Mollel', 'email': 'z@example.com', 'phone': '+255 700 000 505', 'service': 'Land & Property', 'description': 'Please quote for a lease renewal.'}

    def test_unassigned_enquiry_is_redacted_until_taken(self):
        self.client_for(None).post('/api/v1/public/service-requests', self.pay, format='json')
        a, b, sa = self.client_for('staff'), self.client_for('staff2'), self.client_for('superadmin')
        seen = a.get('/api/v1/leads').json()[0]
        self.assertTrue(seen['restricted'])
        self.assertEqual((seen['name'], seen['email'], seen['description']), ('', '', ''))
        self.assertEqual(seen['service'], 'Land & Property')
        self.assertEqual(sa.get('/api/v1/leads').json()[0]['name'], 'Zawadi Mollel')
        lid = seen['id']
        self.assertEqual(a.patch(f'/api/v1/leads/{lid}', {'stage': 'Qualification'}, format='json').status_code, 403)
        r = a.post(f'/api/v1/leads/{lid}/claim')
        self.assertEqual(r.json()['name'], 'Zawadi Mollel')
        self.assertTrue(b.get('/api/v1/leads').json()[0]['restricted'])  # now private to staff + superadmin
        self.assertEqual(b.post(f'/api/v1/leads/{lid}/claim').status_code, 409)
        self.assertEqual(b.patch(f'/api/v1/leads/{lid}', {'stage': 'Qualification'}, format='json').status_code, 403)

    def test_superadmin_assigns_and_only_superadmin_deletes(self):
        self.client_for(None).post('/api/v1/public/service-requests', self.pay, format='json')
        a, sa = self.client_for('staff'), self.client_for('superadmin')
        lid = sa.get('/api/v1/leads').json()[0]['id']
        self.assertEqual(a.patch(f'/api/v1/leads/{lid}', {'assignedTo': str(self.users['staff'].id)}, format='json').status_code, 403)
        r = sa.patch(f'/api/v1/leads/{lid}', {'assignedTo': str(self.users['staff2'].id)}, format='json')
        self.assertEqual(r.json()['assignedTo'], str(self.users['staff2'].id))
        self.assertEqual(sa.patch(f'/api/v1/leads/{lid}', {'assignedTo': 'bogus'}, format='json').status_code, 422)
        self.assertEqual(a.delete(f'/api/v1/leads/{lid}').status_code, 403)
        self.assertEqual(sa.delete(f'/api/v1/leads/{lid}').status_code, 204)
        self.assertEqual(sa.get('/api/v1/leads').json(), [])

    def test_request_for_a_lawyer_is_routed_to_the_linked_staff_account(self):
        sa = self.client_for('superadmin')
        sa.post('/api/v1/lawyers', {'name': 'Karoli Tarimo', 'kind': 'Advocate', 'userId': str(self.users['staff3'].id)}, format='json')
        self.client_for(None).post('/api/v1/public/service-requests', {**self.pay, 'lawyer': 'karoli tarimo'}, format='json')
        mine = self.client_for('staff3').get('/api/v1/leads').json()[0]
        self.assertFalse(mine['restricted'])
        self.assertEqual(mine['name'], 'Zawadi Mollel')
        self.assertTrue(self.client_for('staff').get('/api/v1/leads').json()[0]['restricted'])

    def test_new_enquiry_notifies_the_feed_without_private_text(self):
        self.client_for(None).post('/api/v1/public/service-requests', self.pay, format='json')
        feed = self.client_for('staff2').get('/api/v1/notices').json()
        self.assertTrue(any('ENQ-0001' in n['body'] for n in feed))
        self.assertFalse(any('Zawadi' in n['body'] or 'lease renewal' in n['body'] for n in feed))


class LawyerProfileTests(Base):
    def add(self, sa, **kw):
        r = sa.post('/api/v1/lawyers', {'name': 'Peter Swai', 'kind': 'Advocate', 'position': 'Managing Partner', 'rollNo': '686', 'bio': 'Litigation and conveyancing.',
                                        'specialisations': ['Litigation', 'Land & Property'], 'languages': 'English, Kiswahili', 'email': 'peter@firm.test', **kw}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def test_only_superadmin_manages_profiles(self):
        st = self.client_for('staff')
        self.assertEqual(st.get('/api/v1/lawyers').status_code, 403)
        self.assertEqual(st.post('/api/v1/lawyers', {'name': 'X Y'}, format='json').status_code, 403)
        sa = self.client_for('superadmin')
        l = self.add(sa)
        self.assertEqual(st.patch(f'/api/v1/lawyers/{l["id"]}', {'bio': 'x'}, format='json').status_code, 403)
        self.assertEqual(st.delete(f'/api/v1/lawyers/{l["id"]}').status_code, 403)
        self.assertEqual(sa.post('/api/v1/lawyers', {'name': 'A', 'email': 'bad'}, format='json').status_code, 422)

    def test_public_page_reflects_changes_immediately(self):
        sa, pub = self.client_for('superadmin'), self.client_for(None)
        self.assertEqual(pub.get('/api/v1/public/lawyers').json(), [])
        l = self.add(sa)
        listed = pub.get('/api/v1/public/lawyers').json()
        self.assertEqual([x['name'] for x in listed], ['Peter Swai'])
        self.assertEqual(listed[0]['languages'], ['English', 'Kiswahili'])
        for hidden in ('userId', 'published', 'sortOrder', 'showContact'):
            self.assertNotIn(hidden, listed[0])
        sa.patch(f'/api/v1/lawyers/{l["id"]}', {'bio': 'Updated bio'}, format='json')
        self.assertEqual(pub.get('/api/v1/public/lawyers').json()[0]['bio'], 'Updated bio')
        sa.patch(f'/api/v1/lawyers/{l["id"]}', {'published': False}, format='json')
        self.assertEqual(pub.get('/api/v1/public/lawyers').json(), [])
        self.assertEqual(len(sa.get('/api/v1/lawyers').json()), 1)  # still listed for the Super Admin
        sa.patch(f'/api/v1/lawyers/{l["id"]}', {'published': True}, format='json')
        self.assertEqual(sa.delete(f'/api/v1/lawyers/{l["id"]}').status_code, 204)
        self.assertEqual(pub.get('/api/v1/public/lawyers').json(), [])

    def test_contact_comes_from_the_linked_staff_account_unless_hidden(self):
        sa, pub = self.client_for('superadmin'), self.client_for(None)
        l = self.add(sa, email='', userId=str(self.users['staff'].id))
        self.assertEqual(pub.get('/api/v1/public/lawyers').json()[0]['email'], 'staff@firm.test')
        sa.patch(f'/api/v1/lawyers/{l["id"]}', {'showContact': False}, format='json')
        self.assertEqual(pub.get('/api/v1/public/lawyers').json()[0]['email'], '')

    def test_photo_upload_rules_and_public_serving(self):
        sa, pub = self.client_for('superadmin'), self.client_for(None)
        l = self.add(sa)
        up = lambda name, data: sa.post(f'/api/v1/lawyers/{l["id"]}/photo', {'photo': self._f(name, data)}, format='multipart')
        self.assertEqual(up('x.exe', b'MZ').status_code, 415)
        self.assertEqual(up('x.png', b'<html>').status_code, 415)
        self.assertEqual(up('x.png', png_bytes() + b'0' * (3 * 1048576)).status_code, 413)
        r = up('me.png', png_bytes())
        self.assertEqual(r.status_code, 200, r.content)
        url = pub.get('/api/v1/public/lawyers').json()[0]['photo']
        self.assertTrue(url.startswith(f'/api/v1/public/lawyers/{l["id"]}/photo'))
        img = pub.get(url.split('?')[0])
        self.assertEqual((img.status_code, img['Content-Type']), (200, 'image/png'))
        self.assertEqual(img['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(sa.delete(f'/api/v1/lawyers/{l["id"]}/photo').status_code, 200)
        self.assertEqual(pub.get(url.split('?')[0]).status_code, 404)

    def test_unpublished_photo_is_not_public(self):
        sa, pub = self.client_for('superadmin'), self.client_for(None)
        l = self.add(sa, published=False)
        sa.post(f'/api/v1/lawyers/{l["id"]}/photo', {'photo': self._f('a.png', png_bytes())}, format='multipart')
        self.assertEqual(pub.get(f'/api/v1/public/lawyers/{l["id"]}/photo').status_code, 404)
        self.assertEqual(pub.get('/api/v1/public/lawyers/not-a-uuid/photo').status_code, 404)

    @staticmethod
    def _f(name, data):
        f = io.BytesIO(data)
        f.name = name
        return f


class DocumentFeatureTests(Base):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.client_for('staff'), self.client_for('staff2')
        self.corp = self.mk_client(self.a, 'Kilimo Bora Ltd')
        self.a.post(f'/api/v1/clients/{self.corp["id"]}/contacts', {'name': 'Neema Joseph', 'role': 'Director', 'email': 'neema@kilimo.test'}, format='json')
        self.a.post(f'/api/v1/clients/{self.corp["id"]}/contacts', {'name': 'Said Omar', 'role': 'Company Secretary'}, format='json')

    def test_client_level_documents_for_people_in_a_corporate_client(self):
        f = io.BytesIO(PDF); f.name = 'Opinion on lease.pdf'
        r = self.a.post('/api/v1/documents', {'file': f, 'clientId': self.corp['id'], 'folder': 'Opinions', 'person': 'Neema Joseph'}, format='multipart')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.json()['matterId'], r.json()['clientId'], r.json()['person']), ('', self.corp['id'], 'Neema Joseph'))
        self.assertEqual(self.b.get('/api/v1/documents').json()[0]['name'], 'Opinion on lease')  # client papers are shared firm records
        g = io.BytesIO(PDF); g.name = 'x.pdf'
        self.assertEqual(self.a.post('/api/v1/documents', {'file': g, 'folder': 'Letters'}, format='multipart').status_code, 422)
        self.assertEqual(self.b.delete(f'/api/v1/documents/{r.json()["id"]}').status_code, 204)

    def test_template_catalogue(self):
        t = self.a.get('/api/v1/document-templates').json()
        keys = {x['key'] for x in t}
        self.assertTrue({'engagement_letter', 'demand_letter', 'legal_opinion', 'board_resolution', 'authority_letter', 'meeting_minutes', 'general_letter'} <= keys)
        self.assertEqual(self.client_for(None).get('/api/v1/document-templates').status_code, 401)

    def test_generate_corporate_resolution_stores_a_real_docx(self):
        from docx import Document as Docx
        r = self.a.post('/api/v1/documents/generate', {'template': 'board_resolution', 'clientId': self.corp['id'], 'contactIndex': 0,
                                                       'fields': {'meeting_date': '2030-06-01', 'subject': 'Opening a bank account', 'resolutions': 'That the company opens an account.\nThat Neema Joseph signs.'}}, format='json')
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertTrue(d['generated'])
        self.assertEqual((d['folder'], d['person'], d['status']), ('Corporate', 'Neema Joseph', 'Draft'))
        dl = self.a.get(f'/api/v1/documents/{d["id"]}/versions/1/file')
        self.assertEqual(dl.status_code, 200)
        text = '\n'.join(p.text for p in Docx(io.BytesIO(b''.join(dl.streaming_content))).paragraphs)
        for needle in ('Kilimo Bora Ltd', 'Opening a bank account', 'Neema Joseph', 'That the company opens an account.'):
            self.assertIn(needle, text)
        self.assertEqual(len(os.listdir(settings.STORAGE_DIR)) > 0, True)

    def test_generation_validation(self):
        base = {'template': 'demand_letter', 'clientId': self.corp['id'], 'fields': {}}
        r = self.a.post('/api/v1/documents/generate', base, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertIn('fields.debtor', r.json()['fields'])
        self.assertEqual(self.a.post('/api/v1/documents/generate', {**base, 'template': 'nope'}, format='json').status_code, 422)
        ind = self.mk_client(self.a, 'Juma Mwinyi', type='Individual', regNo='')
        r = self.a.post('/api/v1/documents/generate', {'template': 'board_resolution', 'clientId': ind['id'], 'fields': {}}, format='json')
        self.assertEqual(r.status_code, 422)
        self.assertIn('corporate', r.json()['fields']['template'])
        ok = self.a.post('/api/v1/documents/generate', {'template': 'demand_letter', 'clientId': ind['id'], 'fields': {'debtor': 'ABC Ltd', 'amount': 'TZS 5,000,000', 'basis': 'Unpaid invoice'}}, format='json')
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual(self.a.post('/api/v1/documents/generate', {**base, 'contactIndex': 99, 'fields': {'debtor': 'x', 'amount': '1', 'basis': 'y'}}, format='json').status_code, 422)

    def test_generation_on_a_hidden_matter_is_refused(self):
        mid = self.mk_matter(self.a, self.corp['id']).json()['id']
        r = self.b.post('/api/v1/documents/generate', {'template': 'general_letter', 'matterId': mid, 'fields': {'subject': 'S', 'body': 'B'}}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_contacts_add_edit_delete(self):
        self.assertEqual(self.a.patch(f'/api/v1/clients/{self.corp["id"]}/contacts/0', {'phone': '0700111222'}, format='json').json()['contacts'][0]['phone'], '0700111222')
        self.assertEqual(self.a.post(f'/api/v1/clients/{self.corp["id"]}/contacts', {'name': ''}, format='json').status_code, 422)
        self.assertEqual(len(self.a.delete(f'/api/v1/clients/{self.corp["id"]}/contacts/0').json()['contacts']), 1)
        self.assertEqual(self.a.delete(f'/api/v1/clients/{self.corp["id"]}/contacts/9').status_code, 404)


class FeedTests(Base):
    def test_announcements_direct_messages_and_read_state(self):
        a, b, c = self.client_for('staff'), self.client_for('staff2'), self.client_for('staff3')
        a.post('/api/v1/notices', {'body': 'Office closes at 4pm on Friday.'}, format='json')
        dm = a.post('/api/v1/notices', {'body': 'Please review the Mwanga file.', 'recipientId': str(self.users['staff2'].id)}, format='json').json()
        self.assertEqual(dm['kind'], 'direct')
        self.assertTrue(any(n['id'] == dm['id'] for n in b.get('/api/v1/notices').json()))
        self.assertFalse(any(n['id'] == dm['id'] for n in c.get('/api/v1/notices').json()))  # private to the two people
        self.assertFalse(any(n['id'] == dm['id'] for n in self.client_for('superadmin').get('/api/v1/notices').json()))
        self.assertEqual(len([n for n in c.get('/api/v1/notices').json() if n['kind'] == 'announcement']), 1)
        self.assertEqual(b.post('/api/v1/notices/read', {'all': True}, format='json').status_code, 204)
        self.assertTrue(all(str(self.users['staff2'].id) in n['readBy'] for n in b.get('/api/v1/notices').json()))
        self.assertEqual(a.post('/api/v1/notices', {'body': ' '}, format='json').status_code, 422)
        self.assertEqual(a.post('/api/v1/notices', {'body': 'x', 'recipientId': str(self.users['staff'].id)}, format='json').status_code, 422)

    def test_system_notices_follow_the_work_without_leaking_private_detail(self):
        a, b = self.client_for('staff'), self.client_for('staff2')
        cl = self.mk_client(a)
        mid = self.mk_matter(a, cl['id'], title='Land dispute at Kinondoni').json()['id']
        a.post('/api/v1/events', {'matterId': mid, 'kind': 'Hearing', 'date': '2030-02-01', 'time': '09:30'}, format='json')
        a.post(f'/api/v1/matters/{mid}/notes', {'text': 'SECRET strategy note'}, format='json')
        body = ' '.join(n['body'] for n in b.get('/api/v1/notices').json())
        self.assertIn('Land dispute at Kinondoni', body)
        self.assertIn('Hearing scheduled', body)
        self.assertNotIn('SECRET', body)

    def test_delete_rules(self):
        a, b, sa = self.client_for('staff'), self.client_for('staff2'), self.client_for('superadmin')
        n = a.post('/api/v1/notices', {'body': 'Hello team'}, format='json').json()
        self.assertEqual(b.delete(f'/api/v1/notices/{n["id"]}').status_code, 403)
        self.assertEqual(a.delete(f'/api/v1/notices/{n["id"]}').status_code, 204)
        n2 = a.post('/api/v1/notices', {'body': 'Another'}, format='json').json()
        self.assertEqual(sa.delete(f'/api/v1/notices/{n2["id"]}').status_code, 204)

    def test_private_notes_are_private_even_from_the_superadmin(self):
        a, b, sa = self.client_for('staff'), self.client_for('staff2'), self.client_for('superadmin')
        n = a.post('/api/v1/my/notes', {'title': 'Ideas', 'body': 'Call the registrar'}, format='json').json()
        self.assertEqual(b.get('/api/v1/my/notes').json(), [])
        self.assertEqual(sa.get('/api/v1/my/notes').json(), [])
        self.assertEqual(b.patch(f'/api/v1/my/notes/{n["id"]}', {'body': 'x'}, format='json').status_code, 404)
        self.assertEqual(a.patch(f'/api/v1/my/notes/{n["id"]}', {'body': 'Call registrar tomorrow'}, format='json').json()['body'], 'Call registrar tomorrow')
        self.assertEqual(a.delete(f'/api/v1/my/notes/{n["id"]}').status_code, 204)


class SuperAdminDeleteTests(Base):
    def setUp(self):
        super().setUp()
        self.a, self.sa = self.client_for('staff'), self.client_for('superadmin')
        self.cl = self.mk_client(self.a)
        self.mid = self.mk_matter(self.a, self.cl['id']).json()['id']

    def test_everything_deletable_is_superadmin_only(self):
        t = self.a.post('/api/v1/tasks', {'title': 'T', 'matterId': self.mid}, format='json').json()
        e = self.a.post('/api/v1/events', {'matterId': self.mid, 'kind': 'Hearing', 'date': '2030-02-01', 'time': '09:30'}, format='json').json()
        d = self.a.post('/api/v1/deadlines', {'matterId': self.mid, 'title': 'D', 'due': '2030-02-10'}, format='json').json()
        m = self.a.post('/api/v1/messages', {'matterId': self.mid, 'body': 'hi'}, format='json').json()
        x = self.a.post('/api/v1/expenses', {'matterId': self.mid, 'desc': 'Fee', 'amount': 1000}, format='json').json()
        q = self.a.post('/api/v1/quotes', {'clientId': self.cl['id'], 'amount': 100000}, format='json').json()
        te = self.a.post('/api/v1/time-entries', {'matterId': self.mid, 'hours': 1, 'desc': 'w'}, format='json').json()
        self.a.post(f'/api/v1/matters/{self.mid}/notes', {'text': 'n'}, format='json')
        for path in (f'tasks/{t["id"]}', f'events/{e["id"]}', f'deadlines/{d["id"]}', f'messages/{m["id"]}', f'expenses/{x["id"]}', f'quotes/{q["id"]}',
                     f'time-entries/{te["id"]}', f'matters/{self.mid}/notes/0', f'clients/{self.cl["id"]}', f'matters/{self.mid}'):
            self.assertEqual(self.a.delete(f'/api/v1/{path}').status_code, 403, path)
        for path in (f'tasks/{t["id"]}', f'events/{e["id"]}', f'deadlines/{d["id"]}', f'messages/{m["id"]}', f'expenses/{x["id"]}', f'quotes/{q["id"]}',
                     f'time-entries/{te["id"]}', f'matters/{self.mid}/notes/0'):
            self.assertIn(self.sa.delete(f'/api/v1/{path}').status_code, (200, 204), path)
        self.assertEqual(self.sa.get('/api/v1/tasks').json()[0]['title'].startswith('T'), False)  # only initial tasks may remain
        self.assertFalse([x for x in self.sa.get('/api/v1/tasks').json() if x['id'] == t['id']])
        self.assertEqual(self.sa.delete(f'/api/v1/tasks/{t["id"]}').status_code, 404)

    def test_invoice_with_payments_needs_cascade_and_payment_delete(self):
        inv = self.a.post('/api/v1/invoices', {'clientId': self.cl['id'], 'matterId': self.mid, 'due': '2030-01-01', 'desc': 'Fee', 'qty': 1, 'rate': 100000}, format='json').json()
        self.a.post(f'/api/v1/invoices/{inv["id"]}/payments', {'amount': 50000, 'method': 'Cash'}, format='json')
        self.assertEqual(self.sa.delete(f'/api/v1/invoices/{inv["id"]}').status_code, 409)
        pid = self.sa.get('/api/v1/payments').json()[0]['id']
        self.assertEqual(self.a.delete(f'/api/v1/payments/{pid}').status_code, 403)
        self.assertEqual(self.sa.delete(f'/api/v1/invoices/{inv["id"]}?cascade=1').status_code, 204)
        self.assertEqual((self.sa.get('/api/v1/invoices').json(), self.sa.get('/api/v1/payments').json()), ([], []))

    def test_deleting_a_matter_removes_its_documents_and_files(self):
        f = io.BytesIO(PDF); f.name = 'a.pdf'
        self.a.post('/api/v1/documents', {'file': f, 'matterId': self.mid, 'folder': 'Pleadings'}, format='multipart')
        before = len(os.listdir(settings.STORAGE_DIR))
        self.assertEqual(self.sa.delete(f'/api/v1/matters/{self.mid}').status_code, 204)
        self.assertEqual(len(os.listdir(settings.STORAGE_DIR)), before - 1)
        self.assertEqual(self.sa.get('/api/v1/matters').json(), [])

    def test_client_delete_needs_cascade_when_it_has_cases(self):
        r = self.sa.delete(f'/api/v1/clients/{self.cl["id"]}')
        self.assertEqual((r.status_code, r.json()['error']), (409, 'HAS_DEPENDENTS'))
        self.assertEqual(self.sa.delete(f'/api/v1/clients/{self.cl["id"]}?cascade=1').status_code, 204)
        self.assertEqual((self.sa.get('/api/v1/clients').json(), self.sa.get('/api/v1/matters').json()), ([], []))
        empty = self.mk_client(self.a, 'Empty Ltd', regNo='R-2')
        self.assertEqual(self.sa.delete(f'/api/v1/clients/{empty["id"]}').status_code, 204)

    def test_audit_records_deletions_and_staff_cannot_read_it(self):
        self.sa.delete(f'/api/v1/matters/{self.mid}')
        self.assertTrue(any(a['action'] == 'matter.delete' for a in self.sa.get('/api/v1/audit').json()))
        self.assertEqual(self.a.get('/api/v1/audit').status_code, 403)
