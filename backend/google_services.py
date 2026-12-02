import json
from datetime import datetime, timedelta, timezone
from threading import Lock
from urllib.parse import quote
from urllib.request import Request, urlopen

import jwt


GOOGLE_KEYS = jwt.PyJWKClient('https://www.googleapis.com/oauth2/v3/certs', timeout=5)
GOOGLE_ISSUERS = ('https://accounts.google.com', 'accounts.google.com')
METADATA_TOKEN = ('http://metadata.google.internal/computeMetadata/v1/'
                  'instance/service-accounts/default/token')
SHEETS_READ_ONLY = 'https://www.googleapis.com/auth/spreadsheets.readonly'


def verify_student(credential, client_id, school_domain):
    key = GOOGLE_KEYS.get_signing_key_from_jwt(credential)
    claims = jwt.decode(
        credential,
        key.key,
        algorithms=['RS256'],
        audience=client_id,
        issuer=GOOGLE_ISSUERS,
        options={'require': ['aud', 'iss', 'sub', 'iat', 'exp'], 'strict_aud': True},
    )
    email = str(claims.get('email', '')).strip().casefold()
    local_part, _, email_domain = email.partition('@')
    if (claims.get('email_verified') is not True or claims.get('hd') != school_domain
            or not local_part or email_domain != school_domain):
        raise jwt.InvalidTokenError('Account is outside the school domain')
    return email


def request_json(url, headers, payload=None):
    body = None if payload is None else json.dumps(payload).encode('utf-8')
    request = Request(url, data=body, headers=headers)
    with urlopen(request, timeout=10) as response:
        return json.load(response)


class SheetsReader:
    def __init__(self, account_email, spreadsheet_id, tab):
        self.account_email = account_email
        self.spreadsheet_id = spreadsheet_id
        self.tab = tab
        self.token = ''
        self.expires_at = datetime.min.replace(tzinfo=timezone.utc)
        self.lock = Lock()

    def access_token(self):
        with self.lock:
            if self.expires_at > datetime.now(timezone.utc) + timedelta(seconds=60):
                return self.token

            runtime_token = request_json(METADATA_TOKEN, {'Metadata-Flavor': 'Google'})['access_token']
            account = quote(self.account_email, safe='')
            url = f'https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{account}:generateAccessToken'
            response = request_json(url, {
                'Authorization': f'Bearer {runtime_token}',
                'Content-Type': 'application/json',
            }, {'scope': [SHEETS_READ_ONLY], 'lifetime': '900s'})
            self.token = response['accessToken']
            self.expires_at = datetime.fromisoformat(response['expireTime'])
            return self.token

    def grade_rows(self):
        sheet_range = quote("'" + self.tab.replace("'", "''") + "'", safe='')
        spreadsheet = quote(self.spreadsheet_id, safe='')
        url = f'https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet}/values/{sheet_range}'
        payload = request_json(url, {'Authorization': f'Bearer {self.access_token()}'})
        return payload.get('values', [])[5:]
