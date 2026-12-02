import json
import os
from http import HTTPStatus
from urllib.parse import urlsplit

import jwt

from google_services import SheetsReader, verify_student
from grades import select_grades


def respond(start_response, status, payload, origin=None, preflight=False):
    body = b'' if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
    headers = [
        ('Cache-Control', 'no-store'),
        ('X-Content-Type-Options', 'nosniff'),
        ('Vary', 'Origin'),
    ]
    if payload is not None:
        headers.extend([
            ('Content-Type', 'application/json; charset=utf-8'),
            ('Content-Length', str(len(body))),
        ])
    if origin:
        headers.append(('Access-Control-Allow-Origin', origin))
    if preflight:
        headers.extend([
            ('Access-Control-Allow-Methods', 'POST'),
            ('Access-Control-Allow-Headers', 'Authorization'),
            ('Access-Control-Max-Age', '600'),
        ])
    start_response(f'{status} {HTTPStatus(status).phrase}', headers)
    return [body]


def create_app(settings, verify=verify_student, reader=None):
    origin = settings.get('PORTAL_ORIGIN', '').strip().rstrip('/')
    origin_url = urlsplit(origin)
    if origin_url.scheme != 'https' or not origin_url.netloc or origin_url.path or origin_url.query or origin_url.fragment:
        origin = ''
    client_id = settings.get('GOOGLE_CLIENT_ID', '').strip()
    domain = settings.get('SCHOOL_DOMAIN', '').strip().lower()
    school_year = settings.get('SCHOOL_YEAR', '2026/2027')

    if reader is None:
        account = settings.get('SHEETS_READER_ACCOUNT', '').strip()
        spreadsheet = settings.get('SPREADSHEET_ID', '').strip()
        if account and spreadsheet:
            source = SheetsReader(account, spreadsheet, settings.get('SHEET_TAB', 'Nilai ASAS'))
            reader = source.grade_rows

    def handle(environ, start_response):
        if environ.get('PATH_INFO') != '/api/nilai':
            return respond(start_response, 404, {'status': 'not_found'})
        if not origin or environ.get('HTTP_ORIGIN') != origin:
            return respond(start_response, 403, {'status': 'unauthorized'})

        method = environ.get('REQUEST_METHOD')
        if method == 'OPTIONS':
            return respond(start_response, 204, None, origin, preflight=True)
        if method != 'POST':
            return respond(start_response, 405, {'status': 'unauthorized'}, origin)
        if not client_id or not domain or reader is None:
            return respond(start_response, 503, {'status': 'configuration'}, origin)

        scheme, _, credential = environ.get('HTTP_AUTHORIZATION', '').partition(' ')
        if scheme.lower() != 'bearer' or not credential or len(credential) > 8192:
            return respond(start_response, 401, {'status': 'unauthorized'}, origin)

        try:
            email = verify(credential, client_id, domain)
        except jwt.PyJWKClientConnectionError:
            return respond(start_response, 503, {'status': 'unavailable'}, origin)
        except jwt.PyJWTError:
            return respond(start_response, 401, {'status': 'unauthorized'}, origin)

        try:
            result = select_grades(reader(), email, school_year)
        except (OSError, ValueError, KeyError, TypeError):
            # Do not log tokens, student records, or upstream response bodies.
            print('Portal Nilai ASAS: sumber nilai tidak tersedia.', flush=True)
            return respond(start_response, 503, {'status': 'unavailable'}, origin)

        status = {'ok': 200, 'not_found': 404, 'conflict': 409, 'configuration': 503}[result['status']]
        return respond(start_response, status, result, origin)

    return handle


app = create_app(os.environ)
