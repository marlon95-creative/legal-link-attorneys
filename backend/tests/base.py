import shutil
import tempfile

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from accounts.models import User

PW = 'Str0ng!Passw0rd#1'
_tmp = tempfile.mkdtemp(prefix='lla-test-')


@override_settings(STORAGE_DIR=__import__('pathlib').Path(_tmp), COOKIE_SECURE=False)
class Base(APITestCase):
    def setUp(self):
        cache.clear()
        self.users = {}
        for key in ('superadmin', 'staff', 'staff2', 'staff3'):
            self.users[key] = User.objects.create_user(f'{key}@firm.test', key.title() + ' Person', 'superadmin' if key == 'superadmin' else 'staff', PW, must_change_password=False)

    def client_for(self, key):
        c = APIClient()
        c.defaults['HTTP_X_REQUESTED_WITH'] = 'LLA-WEB'
        if key:
            r = c.post('/api/v1/auth/login', {'email': self.users[key].email, 'password': PW}, format='json')
            assert r.status_code == 200, r.content
        return c

    def mk_client(self, c, name='Acme Trading Ltd', **kw):
        body = {'type': 'Corporate', 'name': name, 'phone': '+255 700 111 222', 'regNo': 'REG-1', **kw}
        r = c.post('/api/v1/clients', body, format='json')
        assert r.status_code == 201, r.content
        return r.json()

    def mk_matter(self, c, client_id, lead_key='staff', **kw):
        body = {'title': 'Test matter', 'type': 'Litigation', 'clientId': client_id, 'priority': 'Normal', 'lead': str(self.users[lead_key].id),
                'team': [], 'parties': [], 'billing': 'Hourly', **kw}
        return c.post('/api/v1/matters', body, format='json')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_tmp, ignore_errors=True)
