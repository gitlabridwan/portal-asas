import json
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app import create_app
from google_services import SheetsReader


ORIGIN = 'https://sekolah.github.io'
DOMAIN = 'sekolah.example'
CLIENT_ID = 'portal.apps.googleusercontent.com'
OPTIONS = {'PORTAL_ORIGIN': ORIGIN, 'SCHOOL_DOMAIN': DOMAIN, 'GOOGLE_CLIENT_ID': CLIENT_ID}
ROWS = [
    ['', 'No.', 'Nama', 'Periode', 'PAI', 'Matematika', 'Email Siswa', 'Catatan'],
    ['', 'Grade 10A'],
    ['', 1, 'Aruna Pradipta', 'Semester Ganjil', 89, 92, 'aruna@sekolah.example', 'Internal A'],
    ['', 1, 'Aruna Pradipta', 'Semester Genap', 0, '#REF!', 'ARUNA@SEKOLAH.EXAMPLE', 'Internal B'],
    ['', 'Grade 10B'],
    ['', 2, 'Cahya Nusantara', 'Semester Ganjil', 76, 82, 'cahya@sekolah.example', 'Internal C'],
]


class PortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def token(self, key=None, **changes):
        now = int(time.time())
        claims = {
            'aud': CLIENT_ID, 'iss': 'https://accounts.google.com', 'sub': 'account-subject',
            'iat': now, 'exp': now + 300, 'hd': DOMAIN, 'email_verified': True,
            'email': 'aruna@sekolah.example', **changes,
        }
        return jwt.encode(claims, key or self.private_key, algorithm='RS256', headers={'kid': 'test-key'})

    def request(self, credential=None, *, origin=ORIGIN, method='POST', rows=ROWS):
        read_count = 0

        def read():
            nonlocal read_count
            read_count += 1
            return rows

        captured = {}

        def start_response(status, headers):
            captured.update(status=int(status.split()[0]), headers=dict(headers))

        application = create_app(OPTIONS, reader=read)
        environ = {'PATH_INFO': '/api/nilai', 'REQUEST_METHOD': method, 'HTTP_ORIGIN': origin,
                   'QUERY_STRING': 'email=cahya@sekolah.example'}
        if credential:
            environ['HTTP_AUTHORIZATION'] = f'Bearer {credential}'
        with patch('google_services.GOOGLE_KEYS.get_signing_key_from_jwt',
                   return_value=jwt.PyJWK.from_dict(jwt.algorithms.RSAAlgorithm.to_jwk(
                       self.private_key.public_key(), as_dict=True))):
            response = b''.join(application(environ, start_response))
        captured['body'] = json.loads(response) if response else None
        captured['reads'] = read_count
        return captured

    def test_each_student_can_read_only_their_own_grades(self):
        aruna = self.request(self.token())
        cahya = self.request(self.token(email='cahya@sekolah.example'))
        self.assertEqual(aruna['status'], 200)
        self.assertEqual(aruna['body']['nama'], 'Aruna Pradipta')
        self.assertEqual(cahya['body']['nama'], 'Cahya Nusantara')
        self.assertEqual(aruna['headers']['Cache-Control'], 'no-store')
        self.assertNotIn('Cahya', str(aruna['body']))
        self.assertNotIn('Aruna', str(cahya['body']))
        self.assertNotIn('Internal', str(aruna['body']))
        self.assertNotIn('@', str(aruna['body']))
        periods = aruna['body']['periode']
        self.assertEqual([x['nama'] for x in periods], ['Semester Ganjil', 'Semester Genap'])
        self.assertEqual(periods[1]['nilai'], [{'mapel': 'PAI', 'nilai': '0'}, {'mapel': 'Matematika', 'nilai': ''}])

    def test_rejects_missing_or_invalid_credentials_without_reading_the_sheet(self):
        invalid_tokens = [
            None, 'invalid', self.token(key=self.other_key), self.token(aud='other'),
            self.token(iss='https://not-google.example'), self.token(exp=int(time.time()) - 10),
            self.token(hd=None), self.token(email_verified=False),
            self.token(hd='other.example', email='student@other.example'),
        ]
        for index, credential in enumerate(invalid_tokens):
            with self.subTest(case=index):
                response = self.request(credential)
                self.assertEqual(response['status'], 401)
                self.assertEqual(response['reads'], 0)

    def test_unregistered_account_gets_no_grades(self):
        response = self.request(self.token(email='unknown@sekolah.example'))
        self.assertEqual(response['status'], 404)
        self.assertEqual(response['body'], {'status': 'not_found'})

    def test_conflicting_account_mapping_gets_no_grades(self):
        conflict = ['', 3, 'Siswa Lain', 'Semester Lain', 88, 87, 'aruna@sekolah.example']
        response = self.request(self.token(), rows=[*ROWS, conflict])
        self.assertEqual(response['status'], 409)
        self.assertEqual(response['body'], {'status': 'conflict'})

    def test_preflight_and_origin_restriction(self):
        response = self.request(method='OPTIONS')
        self.assertEqual(response['status'], 204)
        self.assertEqual(response['headers']['Access-Control-Allow-Origin'], ORIGIN)
        self.assertEqual(response['reads'], 0)
        denied = self.request(self.token(), origin='https://other.example')
        self.assertEqual(denied['status'], 403)
        self.assertNotIn('Access-Control-Allow-Origin', denied['headers'])
        self.assertEqual(denied['reads'], 0)

    def test_sheets_api_uses_only_a_short_lived_read_only_credential(self):
        reader = SheetsReader('asas-sheets-reader@example.iam.gserviceaccount.com', 'sheet-id', 'Nilai ASAS')
        expiration = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        results = [{'access_token': 'runtime'}, {'accessToken': 'reader', 'expireTime': expiration},
                   {'values': [[], [], [], [], [], *ROWS]}]
        with patch('google_services.request_json', side_effect=results) as call:
            self.assertEqual(reader.grade_rows(), ROWS)
            self.assertEqual(reader.access_token(), 'reader')
        self.assertEqual(call.call_count, 3)
        self.assertEqual(call.call_args_list[1].args[2], {
            'scope': ['https://www.googleapis.com/auth/spreadsheets.readonly'], 'lifetime': '900s',
        })
        self.assertEqual(call.call_args_list[2].args[1], {'Authorization': 'Bearer reader'})


if __name__ == '__main__':
    unittest.main()
