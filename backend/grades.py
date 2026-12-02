import re


NON_SUBJECT_HEADERS = {
    'nis', 'nisn', 'kelas', 'rombel', 'nama', 'periode', 'no', 'no.', 'semester',
    'total', 'jumlah', 'rata-rata', 'rerata', 'peringkat', 'ranking', 'keterangan',
    'catatan', 'status', 'predikat',
}
EMPTY_SCORES = {
    '-', '–', '—', '#N/A', '#REF!', '#VALUE!', '#DIV/0!', '#NAME?', '#NUM!',
    '#NULL!', '#ERROR!', '#SPILL!', '#CALC!', '#LOADING!',
}
CLASS_LABEL = re.compile(r'^(?:grade|kelas)\s+(\S.*)$', re.IGNORECASE)
SUMMARY_LABEL = re.compile(r'^(?:rerata|rata-rata)\b', re.IGNORECASE)


def clean(value):
    return ' '.join(str(value if value is not None else '').split())


def cell(row, index):
    return clean(row[index]) if index is not None and index < len(row) else ''


def select_grades(rows, email, school_year):
    if not rows:
        return {'status': 'configuration'}

    headers = [clean(header) for header in rows[0]]
    labels = [header.casefold() for header in headers]
    if labels[2:4] != ['nama', 'periode'] or labels.count('email siswa') != 1:
        return {'status': 'configuration'}

    email_column = labels.index('email siswa')
    class_column = next((i for i, label in enumerate(labels) if label in ('kelas', 'rombel')), None)
    student_id_column = next((i for i, label in enumerate(labels) if label in ('nis', 'nisn')), None)
    subjects = [
        (index, headers[index]) for index in range(4, email_column)
        if headers[index] and labels[index] not in NON_SUBJECT_HEADERS
    ]
    if not subjects:
        return {'status': 'configuration'}

    group = ''
    records = []
    for row in rows[1:]:
        name = cell(row, 2)
        section = CLASS_LABEL.fullmatch(cell(row, 1)) or CLASS_LABEL.fullmatch(name)
        if section:
            group = section.group(1)
            continue
        if not name or SUMMARY_LABEL.match(name) or cell(row, email_column).casefold() != email:
            continue

        grades = []
        for index, subject in subjects:
            score = cell(row, index)
            grades.append({'mapel': subject, 'nilai': '' if score.upper() in EMPTY_SCORES else score})
        records.append({
            'student_name': name,
            'student_id': cell(row, student_id_column),
            'period': {
                'nama': cell(row, 3) or 'Periode belum diisi',
                'kelas': cell(row, class_column) or group,
                'nilai': grades,
            },
        })

    if not records:
        return {'status': 'not_found'}

    names = {record['student_name'].casefold() for record in records}
    ids = [record['student_id'].casefold() for record in records]
    periods = [record['period'] for record in records]
    classes = {period['kelas'].casefold() for period in periods if period['kelas']}
    period_names = {period['nama'].casefold() for period in periods}
    if (len(names) > 1 or len(set(filter(None, ids))) > 1 or len(period_names) != len(periods)
            or (len(classes) > 1 and not all(ids))):
        return {'status': 'conflict'}

    return {'status': 'ok', 'nama': records[0]['student_name'], 'tahunAjaran': school_year, 'periode': periods}
