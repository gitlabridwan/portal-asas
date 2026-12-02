import { config } from './config.js';

const byId = id => document.getElementById(id);
const student = byId('student');
const statusPanel = byId('status');
const select = byId('period');
const googleButton = byId('google-button');
const signout = byId('signout');
const retry = byId('retry');
const labels = {
  loading: ['Memuat nilai', 'Memeriksa akun sekolah Anda.'],
  sign_in: ['Masuk untuk melihat nilai', 'Gunakan akun Google yang terdaftar di sekolah.'],
  unauthorized: ['Akun sekolah diperlukan', 'Pilih akun Google sekolah yang terdaftar.'],
  not_found: ['Data siswa belum ditemukan', 'Hubungi wali kelas untuk memeriksa email sekolah yang terdaftar.'],
  conflict: ['Data nilai perlu diperiksa', 'Hubungi wali kelas untuk memeriksa data dan periode penilaian Anda.'],
  configuration: ['Portal sedang disiapkan', 'Hubungi pengelola sekolah untuk mendapatkan tautan yang aktif.'],
  unavailable: ['Nilai belum bisa dimuat', 'Coba masuk kembali. Jika masalah berlanjut, hubungi wali kelas.'],
  login_unavailable: ['Login Google belum bisa dimuat', 'Periksa koneksi Anda dan muat ulang halaman.']
};

let periods = [];
let activeRequest;

function showStatus(code) {
  const [title, detail] = labels[code] ?? labels.unavailable;
  byId('status-title').textContent = title;
  byId('status-detail').textContent = detail;
  googleButton.hidden = !['sign_in', 'unauthorized', 'not_found', 'conflict', 'unavailable'].includes(code);
  retry.hidden = code !== 'login_unavailable';
  statusPanel.hidden = false;
  student.hidden = true;
  signout.hidden = true;
}

function clearGrades() {
  periods = [];
  for (const id of ['name', 'initials', 'year', 'class', 'period-text', 'summary']) {
    byId(id).textContent = '';
  }
  byId('year').hidden = true;
  select.replaceChildren();
  byId('scores').replaceChildren();
}

function renderPeriod() {
  const current = periods[Number(select.value)];
  const classLabel = byId('class');
  classLabel.hidden = !current.kelas;
  classLabel.textContent = current.kelas ? `Kelas ${current.kelas}` : '';
  byId('period-text').textContent = current.nama;

  const rows = document.createDocumentFragment();
  let filled = 0;
  for (const grade of current.nilai) {
    const row = document.createElement('tr');
    const subject = document.createElement('th');
    const cell = document.createElement('td');
    const value = document.createElement('span');
    subject.scope = 'row';
    subject.textContent = grade.mapel;
    const hasGrade = grade.nilai !== '';
    if (hasGrade) filled += 1;
    value.className = hasGrade ? 'score' : 'pending';
    value.textContent = hasGrade ? grade.nilai : 'Belum diisi';
    cell.append(value);
    row.append(subject, cell);
    rows.append(row);
  }
  byId('scores').replaceChildren(rows);
  byId('summary').textContent = `${filled} dari ${current.nilai.length} nilai terisi`;
}

function showGrades(data) {
  periods = data.periode;
  byId('name').textContent = data.nama;
  byId('initials').textContent = data.nama.split(' ').slice(0, 2)
    .map(word => Array.from(word)[0]).join('').toUpperCase();
  byId('year').textContent = `Tahun Ajaran ${data.tahunAjaran}`;
  byId('year').hidden = false;
  select.replaceChildren(...periods.map((period, index) => new Option(period.nama, String(index))));
  select.value = String(periods.length - 1);
  byId('single-period').hidden = periods.length > 1;
  byId('multiple-periods').hidden = periods.length <= 1;
  renderPeriod();
  statusPanel.hidden = true;
  student.hidden = false;
  signout.hidden = config.mode !== 'live';
}

function signOut() {
  activeRequest?.abort();
  clearGrades();
  showStatus('sign_in');
}

async function loadGrades({ credential }) {
  activeRequest?.abort();
  const request = new AbortController();
  activeRequest = request;
  clearGrades();
  showStatus('loading');

  try {
    const response = await fetch(new URL('/api/nilai', config.apiOrigin), {
      method: 'POST',
      headers: { Authorization: `Bearer ${credential}` },
      credentials: 'omit',
      cache: 'no-store',
      redirect: 'error',
      signal: request.signal
    });
    const data = await response.json();
    if (request.signal.aborted) return;
    if (response.ok && data.status === 'ok' && data.periode?.length) showGrades(data);
    else showStatus(data.status);
  } catch {
    if (!request.signal.aborted) showStatus('unavailable');
  }
}

function setupLogin() {
  if (!config.googleClientId.endsWith('.apps.googleusercontent.com') ||
      !/^https:\/\/[^/?#]+\/?$/.test(config.apiOrigin)) {
    showStatus('configuration');
    return;
  }

  const script = document.createElement('script');
  script.src = 'https://accounts.google.com/gsi/client';
  script.async = true;
  script.onload = () => {
    const googleIdentity = window.google?.accounts?.id;
    if (!googleIdentity) {
      showStatus('login_unavailable');
      return;
    }
    googleIdentity.initialize({ client_id: config.googleClientId, callback: loadGrades });
    showStatus('sign_in');
    googleIdentity.renderButton(googleButton, { theme: 'outline', size: 'large', locale: 'id' });
  };
  script.onerror = () => showStatus('login_unavailable');
  document.head.append(script);
}

select.addEventListener('change', renderPeriod);
signout.addEventListener('click', signOut);
retry.addEventListener('click', () => window.location.reload());

if (config.mode === 'demo') {
  const { demoGrades } = await import('./demo.js');
  byId('demo-label').hidden = false;
  showGrades(demoGrades);
} else if (config.mode === 'live') {
  window.addEventListener('pagehide', () => {
    if (periods.length || activeRequest) signOut();
  });
  setupLogin();
} else {
  showStatus('configuration');
}
