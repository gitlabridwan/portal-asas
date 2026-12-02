# Portal Nilai ASAS

Portal akademik SMA Embun Pagi Islamic School. Siswa membuka satu tautan, masuk dengan akun Google sekolah, lalu melihat nilai mata pelajaran dan periode penilaiannya. Guru mengelola nilai dari satu Google Sheets.

## Terbitkan demo di GitHub Pages

1. Ekstrak ZIP dan buat repositori GitHub, misalnya `portal-nilai-asas`.
2. Unggah isi folder hasil ekstrak ke akar repositori dan commit ke branch `main`. Pastikan `docs/index.html` langsung berada di dalam repositori.
3. Di GitHub, buka **Settings → Pages**. Pada **Source**, pilih **Deploy from a branch**, lalu pilih branch **main** dan folder **`/docs`**. Klik **Save**.
4. Buka tautan yang ditampilkan GitHub Pages. Demo bisa dicoba langsung dengan memilih Semester Ganjil atau Semester Genap.

Jika menggunakan Git, jalankan perintah ini dari folder hasil ekstrak. Buat repositori kosong di GitHub sebelum melakukan push.

```bash
git init -b main
git add .
git commit -m "Tambahkan Portal Nilai ASAS"
git remote add origin https://github.com/USERNAME/portal-nilai-asas.git
git push -u origin main
```

Untuk melihat demo di komputer sendiri, jalankan `python -m http.server 8000 --directory docs` dari folder proyek, lalu buka `http://localhost:8000`. GitHub Pages hanya menyajikan file dari `docs/`. Isi `docs/demo.js` adalah data contoh.

## Hubungkan nilai asli

GitHub Pages menyajikan tampilan. Google Cloud Run memverifikasi login dan mengambil nilai dari Google Sheets. Gunakan proyek Google Cloud milik sekolah dengan billing aktif dan akses pemasangan yang sesuai. Untuk tahap awal, pakai file nilai uji. Penyebaran kode backend dan pengaturan akun Google dikerjakan sekali. Guru selanjutnya cukup mengubah isi Google Sheets.

### 1. Siapkan tab Nilai ASAS

Jika file induk masih berlabel `.XLSX`, pilih **File → Simpan sebagai Google Spreadsheet**. Gunakan ID file hasil konversi. ID berada di antara `/d/` dan `/edit` pada URL file.

| Lokasi | Isi |
| --- | --- |
| Baris 6, kolom C | `Nama` |
| Baris 6, kolom D | `Periode` |
| `E6:R6` pada file sekolah | 14 judul mata pelajaran, dari PAI sampai Sejarah Lanjut |
| `S6` pada file sekolah, sesudah mapel terakhir | `Email Siswa` |
| Baris 7 dan seterusnya | Satu baris nilai per siswa untuk setiap periode |

Isi kolom S dengan email Google Workspace sekolah pada baris setiap siswa. Isi kolom D dengan periode penilaian yang berlaku. Baris kelompok seperti `Grade 10A` di kolom B atau C boleh dipertahankan. Jika ada kolom rekap, taruh `Email Siswa` sebelum kolom rekap. Untuk mapel baru, sisipkan kolom sebelum `Email Siswa`. Untuk siswa yang sama pada periode berbeda, ulangi nama dan emailnya serta gunakan label periode berbeda. `Kelas` atau `Rombel` bisa dipakai untuk mencatat kelas secara eksplisit. Jika siswa berpindah kelas, cantumkan `NIS` atau `NISN` yang sama di kedua baris. Biarkan sel nilai kosong untuk nilai yang belum diisi.

Pertahankan setelan **Bagikan → Akses umum → Dibatasi**. Beri izin **Pelihat** ke akun layanan `asas-sheets-reader` yang dibuat pada langkah 3. Siswa memperoleh nilai melalui portal.

### 2. Buat Google OAuth Client ID

Di Google Cloud, buka **Google Auth Platform**. Siapkan **Branding** dan **Audience**. Untuk portal dengan satu domain Google Workspace sekolah, pilih **Internal** pada proyek di organisasi sekolah. Buat satu **OAuth client** bertipe **Web application**.

Di **Authorized JavaScript origins**, masukkan origin halaman GitHub Pages, misalnya `https://USERNAME.github.io`. Origin adalah bagian URL yang hanya berisi skema dan nama host. Jika URL portal berakhiran `/portal-nilai-asas/`, bagian tersebut berada di luar origin. Salin **Client ID**. Tombol login menggunakan callback JavaScript, sehingga kolom redirect URI boleh dikosongkan.

### 3. Siapkan akun layanan dan terbitkan backend

Jalankan di terminal dengan Google Cloud CLI, misalnya Cloud Shell atau Git Bash. Ganti `PROJECT_ID` dengan ID proyek Google Cloud sekolah. Hubungi admin jika izin membuat akun layanan, membangun Cloud Run, atau berbagi file ke akun layanan diatur oleh organisasi.

```bash
gcloud config set project PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  iamcredentials.googleapis.com sheets.googleapis.com

gcloud iam service-accounts create asas-portal-runtime
gcloud iam service-accounts create asas-sheets-reader

gcloud iam service-accounts add-iam-policy-binding \
  asas-sheets-reader@PROJECT_ID.iam.gserviceaccount.com \
  --member=serviceAccount:asas-portal-runtime@PROJECT_ID.iam.gserviceaccount.com \
  --role=roles/iam.serviceAccountTokenCreator
```

Akun `asas-portal-runtime` meminta token jangka pendek untuk akun `asas-sheets-reader` dengan izin Sheets hanya baca. Beri akun `asas-sheets-reader@PROJECT_ID.iam.gserviceaccount.com` izin **Pelihat** pada file induk. Alur ini menggunakan identitas layanan bawaan Cloud Run.

Di folder `backend`, buat file `env.yaml` yang hanya disimpan di komputer pengelola. Ganti semua contoh dengan konfigurasi sekolah. `PORTAL_ORIGIN` harus sama persis dengan origin frontend yang didaftarkan di Google.

```yaml
PORTAL_ORIGIN: "https://USERNAME.github.io"
GOOGLE_CLIENT_ID: "GANTI.apps.googleusercontent.com"
SCHOOL_DOMAIN: "sekolah.example"
SHEETS_READER_ACCOUNT: "asas-sheets-reader@PROJECT_ID.iam.gserviceaccount.com"
SPREADSHEET_ID: "GANTI_DENGAN_ID_SPREADSHEET"
SHEET_TAB: "Nilai ASAS"
SCHOOL_YEAR: "2026/2027"
```

Jalankan dari folder `backend`.

```bash
gcloud run deploy asas-portal-api --source . --region asia-southeast2 \
  --service-account asas-portal-runtime@PROJECT_ID.iam.gserviceaccount.com \
  --no-invoker-iam-check --env-vars-file env.yaml
```

Endpoint Cloud Run dapat dijangkau oleh browser. Endpoint memverifikasi tanda tangan token Google, Client ID, penerbit dan masa berlaku token, domain Workspace, serta email terverifikasi sebelum mengakses file. Salin URL HTTPS yang ditampilkan Cloud Run.

### 4. Aktifkan mode nilai asli

Edit `docs/config.js`, lalu commit dan push perubahan. Gunakan Client ID yang sama dengan pengaturan backend dan URL HTTPS Cloud Run.

```js
export const config = {
  mode: 'live',
  googleClientId: 'GANTI.apps.googleusercontent.com',
  apiOrigin: 'https://URL-CLOUD-RUN'
};
```

Buka GitHub Pages dan uji dengan dua akun siswa dari domain sekolah. Pastikan tiap akun hanya melihat nilainya sendiri, pilihan periode bekerja, dan akun sekolah yang belum terdaftar melihat pesan **Data siswa belum ditemukan**. Setelah selesai, bagikan URL GitHub Pages yang sama kepada siswa. Data dibaca saat siswa masuk ke portal. Simpan nilai asli, daftar email siswa, dan konfigurasi backend di layanan sekolah yang telah disiapkan.

Untuk menguji backend dengan data contoh, jalankan perintah berikut dari akar repositori.

```bash
python -m pip install -r backend/requirements.txt
python -m unittest discover -s backend -v
```

## Rujukan

- [Menerbitkan situs dari branch GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
- [Menyiapkan tombol Sign in with Google](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)
- [Memverifikasi ID token Google di backend](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
- [Menerbitkan layanan Python ke Cloud Run](https://docs.cloud.google.com/run/docs/quickstarts/build-and-deploy/deploy-python-service)
- [Membuat token sementara dengan IAM Credentials](https://docs.cloud.google.com/iam/docs/reference/credentials/rest/v1/projects.serviceAccounts/generateAccessToken)
