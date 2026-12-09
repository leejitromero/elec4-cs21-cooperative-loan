from pathlib import Path
import shutil
import tempfile
import unittest
from app import create_app
from scripts.seed import sample_credentials


class AppCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_dir = tempfile.TemporaryDirectory()
        root = Path(cls.fixture_dir.name)
        cls.base_db, cls.credentials_path = root / 'fixture.db', root / 'credentials.txt'
        cls.fixture_app = create_app({'TESTING': True, 'LOAD_SAMPLES': True, 'DATABASE': cls.base_db,
                                     'CREDENTIALS_FILE': cls.credentials_path,
                                     'HOLIDAY_CACHE': root / 'holidays', 'SECRET_KEY': 'unit-test-session-only',
                                     'APP_ENV': 'development', 'XENDIT_SECRET_KEY': '', 'XENDIT_CALLBACK_TOKEN': ''})
        with cls.fixture_app.app_context():
            cls.passwords = sample_credentials()

    @classmethod
    def tearDownClass(cls):
        cls.fixture_dir.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / 'test.db'
        shutil.copyfile(self.base_db, path)
        self.app = create_app({'TESTING': True, 'DATABASE': path, 'LOAD_SAMPLES': False,
                               'CREDENTIALS_FILE': self.credentials_path,
                               'HOLIDAY_CACHE': Path(self.temp.name) / 'holidays', 'SECRET_KEY': 'unit-test-session-only',
                               'APP_ENV': 'development',
                               'XENDIT_SECRET_KEY': '', 'XENDIT_CALLBACK_TOKEN': ''})
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def csrf(self):
        self.client.get('/login')
        with self.client.session_transaction() as session:
            return session['csrf_token']

    def login(self, role='admin', email=None, password=None):
        emails = {'admin': 'admin@coop.demo', 'member': 'member1@coop.demo',
                  'bookkeeper': 'bookkeeper1@coop.demo', 'loan_officer': 'loan_officer1@coop.demo'}
        return self.client.post('/login', data={'email': email or emails[role],
                                                 'password': password or self.passwords[role], 'csrf_token': self.csrf()})

    def mutate(self, path, data=None, method='POST'):
        with self.client.session_transaction() as session:
            token = session.get('csrf_token')
        if not token:
            token = self.csrf()
        return self.client.open(path, method=method, json={} if data is None else data, headers={'X-CSRF-Token': token})
