# Dua AI agent untuk kegiatan harian

Repo ini berisi dua agent yang berjalan sesuai jadwal:

| Agent | Masalah yang dibantu | Yang dikerjakan agent | Yang tetap Anda kerjakan |
|---|---|---|---|
| [**Job hunt**](#agent-1-job-hunt) | Mengecek lowongan satu per satu menyita waktu | Mencari lowongan system analyst di 4 situs, menyaring, menilai, lalu mencatatnya di tabel | Memilih dan melamar |
| [**Pengingat monev**](#agent-2-pengingat-monev) | Sering lupa mengisi laporan monitoring dan evaluasi (monev) harian | Mengingatkan, bertanya, lalu merapikan jawaban Anda sesuai kolom laporan | Menjawab, memeriksa, dan mengirim laporan |

Agent tidak pernah melamar kerja atau mengirim laporan. Keduanya bisa memakai Gemini, DeepSeek, Claude, atau AI lain.

> CV, kriteria, dan alamat portal di repo ini hanya contoh. Ganti dengan milik Anda sebelum dipakai.

## Daftar isi

- [Mulai cepat](#mulai-cepat)
- [Agent 1: Job hunt](#agent-1-job-hunt)
- [Agent 2: Pengingat monev](#agent-2-pengingat-monev)
- [Memilih AI](#memilih-ai)
- [Isi repo](#isi-repo)
- [Privasi dan keamanan](#privasi-dan-keamanan)
- [Keterbatasan](#keterbatasan)
- [Bila ada masalah](#bila-ada-masalah)

## Mulai cepat

**Ingin mencoba job hunt?** Anda butuh Python 3 dan Git. Cara ini belum memakai AI, jadi tidak perlu API key.

```
git clone https://github.com/Shendyrf/ai-agent-harian.git
cd ai-agent-harian/job-hunt
pip install -r requirements.txt
python cek_sumber.py
python cari_lowongan.py
```

`cek_sumber.py` memeriksa apakah keempat situs bisa dibaca. `cari_lowongan.py` menyimpan hasilnya di `lowongan.xlsx`.

**Ingin mencoba pengingat monev?** Tidak perlu memasang apa pun. Salin isi [`pengingat-monev/prompt.md`](pengingat-monev/prompt.md) ke AI chat yang biasa Anda pakai, lalu ceritakan kegiatan hari ini.

---

## Agent 1: Job hunt

### Cara kerjanya

1. **Mencari** lowongan di Kalibrr, Glints, Dealls, dan Himalayas.
2. **Menyaring** dengan aturan tetap: posisi, lokasi, gaji, syarat pengalaman, umur lowongan, dan duplikat.
3. **Mencocokkan** syarat lowongan dengan profil keahlian Anda.
4. **Menilai** dengan AI, hanya untuk lowongan yang lolos.
5. **Mencatat** hasilnya di Excel atau Google Sheet.

Langkah 1 sampai 3 dan 5 dikerjakan script Python. AI hanya dipakai di langkah 4, maksimal 10 lowongan sekali jalan, supaya hasil saringannya konsisten dan biayanya kecil.

<details>
<summary><b>Lihat diagram alur job hunt</b></summary>

![Alur agent job hunt](diagram/AD-01.png)

</details>

### Contoh hasil

Data di bawah ini fiktif, dan hanya sebagian kolom yang ditampilkan.

| Skor | Posisi | Perusahaan | Cara kerja | Cocok CV | Saran AI | Job Value | Status |
|---|---|---|---|---|---|---|---|
| 84 | System Analyst | PT Contoh Satu | Remote | 88% | Lamar | Tinggi | Baru |
| 61 | IT System Analyst | PT Contoh Dua | Onsite | 67% | Pertimbangkan | Sedang | Baru |

- **Skor** dihitung script dari posisi, lokasi, pengalaman, gaji, umur lowongan, dan kecocokan CV.
- **Saran AI** menilai peluang Anda: Lamar, Pertimbangkan, atau Lewati. Alasannya ditulis di kolom Catatan AI.
- **Job Value** menilai seberapa berharga pekerjaan itu bila diterima: Tinggi, Sedang, atau Rendah.
- **Status** dan **Catatan** diisi sendiri oleh Anda dan tidak ditimpa agent.

### 1. Sesuaikan dengan diri Anda

Ubah tiga file di folder `job-hunt`:

| File | Isinya |
|---|---|
| `config.json` | Gaji minimum, batas pengalaman, kata kunci, wilayah, dan perusahaan yang dilewati |
| `cv_profil.json` | Keahlian yang sudah dan belum Anda punya, untuk menghitung kecocokan |
| `cv.md` | Ringkasan CV yang dibaca AI, tanpa nama dan kontak |

Isi `config.json`:

| Pengaturan | Arti |
|---|---|
| `gaji_minimum` | Lowongan dengan gaji tertinggi di bawah angka ini dibuang. Lowongan tanpa info gaji tetap masuk |
| `maks_syarat_pengalaman_tahun` | Lowongan yang meminta pengalaman lebih dari ini dibuang |
| `maks_umur_lowongan_hari` | Lowongan yang tayang lebih lama dari ini dibuang |
| `abaikan_perusahaan` | Nama perusahaan yang dilewati, ditulis dengan huruf kecil |
| `kata_kunci` | Kata pencarian di Kalibrr, Dealls, dan Himalayas |
| `halaman_glints` | Halaman pencarian Glints, diambil dari akhir alamat `glints.com/id/find-jobs/...` |
| `wilayah_bandung`, `wilayah_jakarta` | Nama kota yang diterima. Lowongan remote selalu diterima |

Di `cv_profil.json`, teks di sebelah kanan setiap keahlian adalah pola pencarian (regex). Cara termudah adalah memindahkan keahlian antara bagian `punya` dan `belum`.

### 2. Pilih cara menjalankannya

| Cara | Perintah | Hasil | Butuh AI |
|---|---|---|---|
| A. Tanpa AI | `python cari_lowongan.py` | Excel | Tidak |
| B. Dengan AI di komputer | `python agent.py` | Excel dan saran AI | Ya |
| C. Terjadwal dengan Google Sheet | `cloud.py`, lihat di bawah | Google Sheet dan saran AI | Ya |

Untuk cara B dan C, atur dulu [AI yang dipakai](#memilih-ai). Notifikasi `agent.py` hanya muncul di Windows; di sistem lain hasilnya tetap tersimpan.

### 3. Pasang Google Sheet (khusus cara C)

1. Jalankan `python cari_lowongan.py` sekali. Bila ada lowongan yang lolos, terbentuk `lowongan.xlsx` dengan kolom yang dibutuhkan.
2. Unggah file itu ke Google Drive, buka, lalu pilih **File > Simpan sebagai Google Spreadsheet**. Nama sheet harus tetap `Lowongan`.
3. Di spreadsheet itu, buka **Ekstensi > Apps Script**. Ganti isinya dengan [`apps_script.gs`](job-hunt/apps_script.gs), lalu simpan.
4. Pilih fungsi `siapkan`, klik **Jalankan**, dan beri izin. Kunci rahasia `SHEET_KUNCI` muncul di log eksekusi.
5. Klik **Deploy > Deployment baru > Aplikasi web**. Jalankan sebagai **Saya**, dengan akses **Siapa saja**. Salin alamatnya sebagai `SHEET_URL`.
6. Atur `SHEET_URL` dan `SHEET_KUNCI` sebagai environment variable di tempat agent dijalankan.

Akses "Siapa saja" diperlukan supaya script bisa menghubungi spreadsheet. Permintaan tanpa kunci yang benar ditolak, jadi jangan bagikan kuncinya.

Lalu jadwalkan salah satu:

- **Script biasa**, misalnya dengan cron atau Task Scheduler. Jalankan berurutan:
  ```
  python cloud.py cari
  python cloud.py nilai
  python cloud.py simpan
  ```
  Bila `cari` menampilkan `LOWONGAN BARU: 0`, dua perintah berikutnya tidak perlu dijalankan.
- **AI agent yang bisa menjalankan terminal dan punya jadwal.** Pakai [`prompt.md`](job-hunt/prompt.md). Agent menilai sendiri, jadi `cloud.py nilai` dan API key tidak diperlukan.

Jadwal yang saya pakai: Senin sampai Jumat, pukul 12.15 dan 16.15 WIB.

---

## Agent 2: Pengingat monev

### Cara kerjanya

1. **Mencari** file yang Anda kerjakan hari itu, bila AI-nya punya akses ke penyimpanan file.
2. **Bertanya** tentang hal yang tidak bisa dibuktikan dari file, yaitu pembelajaran dan kendala.
3. **Menyusun** jawaban Anda menjadi tiga kolom: Uraian aktivitas, Pembelajaran yang diperoleh, dan Kendala yang dialami.
4. **Mengisi formulir** saat Anda mengklik tombol bookmark. Anda memeriksa dan mengirimnya sendiri.

<details>
<summary><b>Lihat diagram alur pengingat monev</b></summary>

![Alur agent pengingat monev](diagram/AD-02.png)

</details>

### Contoh percakapan

> **Agent:** Hari ini Anda melakukan yang mana? Balas nomornya, satu detail, dan kendalanya bila ada.
>
> **Anda:** 2, baca dokumen kebutuhan modul absensi. Jadi paham beda aturan lembur hari kerja dan hari libur. Kendalanya ada istilah yang belum jelas, sudah dicatat untuk ditanyakan ke mentor.

Agent lalu memberi satu blok yang siap disalin:

```
MONEV 2026-01-15
[Uraian aktivitas]
Saya membaca dokumen kebutuhan modul absensi untuk memahami aturan yang berlaku, termasuk aturan lembur pada hari kerja dan hari libur.
[Pembelajaran yang diperoleh]
Saya memahami bahwa aturan lembur pada hari kerja berbeda dengan aturan lembur pada hari libur, sehingga keduanya perlu dibaca secara terpisah.
[Kendala yang dialami]
Saya menemukan beberapa istilah di dalam dokumen yang belum jelas artinya. Istilah tersebut sudah saya catat untuk ditanyakan kepada mentor.
```

### 1. Pasang pengingatnya

Buka [`prompt.md`](pengingat-monev/prompt.md), lalu ganti `<FOLDER_KERJA>` dan `<ALAMAT_FORMULIR>`. Pilih sesuai AI Anda:

| AI yang Anda punya | Cara memakainya |
|---|---|
| Punya fitur jadwal dan akses file | Jadwalkan prompt itu setiap sore. Beri akses baca saja |
| Punya fitur jadwal, tanpa akses file | Jadwalkan prompt itu. Agent langsung bertanya |
| AI chat biasa | Pasang pengingat di kalender, lalu tempel prompt itu saat pengingat berbunyi |

Jadwal yang saya pakai: Senin sampai Jumat, pukul 16.45 WIB.

### 2. Pasang tombol isi otomatis (opsional)

Tanpa tombol ini, Anda tetap bisa menyalin isi tiap kolom secara manual.

1. Buka [`tombol.js`](pengingat-monev/tombol.js), lalu ganti `https://portal-laporan.example.com` dengan alamat portal Anda.
2. Di folder `pengingat-monev`, jalankan `python buat_bookmark.py`. Script ini membuat `bookmark.txt`.
3. Di browser, tambahkan bookmark baru. Beri nama **Isi Monev**, lalu tempel seluruh isi `bookmark.txt` ke kolom **URL**.
4. Untuk memakainya, salin blok dari agent, buka formulir laporan, lalu klik bookmark itu.

Tombol ini dibuat untuk portal yang:

- alamat formulirnya memuat tanggal, misalnya `...?date=2026-01-15`;
- punya tiga kolom isian dengan nama yang sama seperti contoh di atas.

Bila portal Anda berbeda, `tombol.js` perlu disesuaikan. Tombol menolak mengisi bila tanggalnya tidak sama atau ada kolom yang kurang dari 100 karakter, dan bertanya dulu sebelum mengganti teks yang sudah ada.

---

## Memilih AI

Bagian ini hanya untuk job hunt cara B dan C. Kodenya memakai format API OpenAI yang didukung banyak penyedia, jadi mengganti AI cukup lewat tiga environment variable:

| Variable | Isi |
|---|---|
| `AI_BASE_URL` | Alamat API penyedia |
| `AI_MODEL` | Nama model |
| `AI_API_KEY` | API key Anda. Boleh kosong untuk model lokal |

| Penyedia | `AI_BASE_URL` | Daftar model dan API key |
|---|---|---|
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` | [Dokumentasi Gemini](https://ai.google.dev/gemini-api/docs/openai) |
| DeepSeek | `https://api.deepseek.com` | [Dokumentasi DeepSeek](https://api-docs.deepseek.com/) |
| Claude | `https://api.anthropic.com/v1` | [Dokumentasi Claude](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk) |
| Lainnya atau model lokal | Alamat API berformat OpenAI | Sesuai penyedianya |

Contoh di Windows (PowerShell):

```powershell
$env:AI_BASE_URL = "https://api.deepseek.com"
$env:AI_MODEL = "nama-model"
$env:AI_API_KEY = "API key Anda"
python agent.py
```

Contoh di macOS atau Linux:

```bash
export AI_BASE_URL="https://api.deepseek.com"
export AI_MODEL="nama-model"
export AI_API_KEY="API key Anda"
python3 agent.py
```

Pengaturan ini hanya berlaku di jendela terminal yang sama. Biaya API mengikuti penyedianya. Bila `AI_BASE_URL` dan `AI_MODEL` tidak diatur, `agent.py` mencoba memakai Claude Code yang sudah login di komputer.

## Isi repo

```
job-hunt/
  config.json          kriteria pencarian
  cv_profil.json       daftar keahlian untuk menghitung kecocokan
  cv.md                contoh ringkasan CV
  panduan_nilai.md     aturan penilaian untuk AI
  cek_sumber.py        memeriksa apakah situs bisa dibaca
  cari_lowongan.py     mencari, menyaring, dan menyimpan ke Excel
  ai.py                penghubung ke AI pilihan Anda
  agent.py             versi komputer dengan AI
  cloud.py             versi terjadwal dengan Google Sheet
  apps_script.gs       penghubung ke Google Sheet
  prompt.md            instruksi untuk AI agent terjadwal
pengingat-monev/
  prompt.md            instruksi pengingat
  tombol.js            kode tombol isi otomatis
  buat_bookmark.py     mengubah tombol.js menjadi bookmark
diagram/               gambar alur dan sumber draw.io
```

## Privasi dan keamanan

- **CV:** isi `cv.md` dikirim ke penyedia AI yang Anda pilih. Jangan tulis nama atau kontak, dan jangan unggah CV asli ke repo publik.
- **Kunci:** simpan API key, `SHEET_URL`, dan `SHEET_KUNCI` sebagai environment variable, bukan di dalam kode.
- **Teks lowongan dan isi file dianggap data.** AI diminta mengabaikan perintah yang tertulis di dalamnya.
- **Akses dibatasi.** Penghubung Google Sheet hanya bisa membaca daftar dan menambah baris.
- **Tidak mengarang.** Agent monev diminta bertanya bila informasinya kurang. Tetap periksa isinya sebelum mengirim.

## Keterbatasan

- Job hunt dibuat untuk posisi **system analyst** di **Bandung, Jakarta, dan remote**. Untuk posisi lain, mengganti `config.json` saja tidak cukup: pola judul `UTAMA`, `DEKAT`, dan `BISNIS` di `cari_lowongan.py` serta isi `cv_profil.json` dan `panduan_nilai.md` juga perlu diubah.
- Situs lowongan bisa mengubah tampilannya sewaktu-waktu, sehingga script perlu disesuaikan.
- Beberapa situs bisa menolak permintaan dari server cloud. Dalam pemakaian saya, halaman detail Kalibrr tidak terbaca dari cloud, jadi yang dinilai hanya deskripsi singkatnya.
- Sambungan `ai.py` baru diuji dengan server tiruan, belum dengan setiap penyedia di atas.
- Script ini untuk pemakaian pribadi dan memberi jeda antar permintaan. Periksa ketentuan tiap situs sebelum memakainya.

## Bila ada masalah

| Pesan atau gejala | Yang perlu dilakukan |
|---|---|
| `lowongan.xlsx sedang dibuka` | Tutup Excel, lalu jalankan lagi |
| `format halaman berubah` atau `tidak ada data` | Situsnya mungkin berubah. Jalankan `python cek_sumber.py` untuk melihat situs mana |
| `lowongan.xlsx` tidak terbentuk | Tidak ada lowongan yang lolos. Longgarkan `config.json` atau `min_cocok_persen` di `cv_profil.json` |
| `perintah claude tidak ditemukan` | `AI_BASE_URL` dan `AI_MODEL` belum diatur di terminal itu |
| `API menjawab 401` | API key salah atau belum aktif |
| `jawaban AI bukan JSON yang diminta` | Jalankan lagi, atau coba model lain |
| `kunci salah` | `SHEET_KUNCI` tidak sama dengan yang muncul di log Apps Script |
| `spreadsheet tidak menjawab dengan benar` | Periksa apakah akses aplikasi web sudah **Siapa saja** |
| Tombol menampilkan `Buka dulu formulir laporan harian` | Alamat portal di `tombol.js` belum sesuai, atau alamat formulir tidak memuat tanggal |

## Teknologi

Python, Google Apps Script, JavaScript, API AI berformat OpenAI, dan draw.io.

Cara mengisi kolom pada `tombol.js` terinspirasi dari ekstensi browser buatan seorang teman.
