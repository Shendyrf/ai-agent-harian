# Dua AI agent untuk kegiatan harian

Dua agent terjadwal yang menyiapkan bahan dan mengingatkan. **Keputusan dan pengiriman tetap dilakukan manusia.** Bisa memakai Gemini, DeepSeek, Claude, atau AI lain.

> Alamat portal, CV, dan kriteria di repo ini sudah disamarkan atau diganti contoh.

| Agent | Jadwal (WIB) | Tugas |
|---|---|---|
| [Job hunt](job-hunt) | Senin-Jumat, 12.15 dan 16.15 | Mencari, menyaring, dan menilai lowongan system analyst, lalu mencatatnya di Google Sheet |
| [Pengingat monev](pengingat-monev) | Senin-Jumat, 16.45 | Mengingatkan laporan monev harian dan menyusun isinya dari file kerja dan jawaban pengguna |

## Prinsip rancangan

- **Aturan pasti dikerjakan script, penilaian dikerjakan AI.** Lokasi, gaji, pengalaman, dan duplikat disaring dengan Python. AI hanya menilai yang lolos.
- **Tidak mengarang.** File hanya membuktikan bahwa file itu dikerjakan. Pembelajaran dan kendala selalu ditanyakan.
- **Manusia yang memutuskan.** Agent tidak melamar kerja dan tidak mengirim laporan.
- **Teks dari luar adalah data.** Perintah yang tertulis di dalam lowongan atau file diabaikan.
- **Tidak terikat satu AI.** Penyedia diganti lewat pengaturan, bukan lewat kode.

## Alur

### Job hunt

![Alur agent job hunt](diagram/AD-01.png)

### Pengingat monev

![Alur agent pengingat monev](diagram/AD-02.png)

Sumber gambar: [`diagram/diagram.drawio`](diagram/diagram.drawio)

## Memilih AI

Job hunt memakai API berformat OpenAI yang didukung banyak penyedia. Atur tiga environment variable:

| Penyedia | `AI_BASE_URL` | Nama model |
|---|---|---|
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` | [dokumentasi Gemini](https://ai.google.dev/gemini-api/docs/openai) |
| DeepSeek | `https://api.deepseek.com` | [dokumentasi DeepSeek](https://api-docs.deepseek.com/) |
| Claude | `https://api.anthropic.com/v1` | [dokumentasi Claude](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk) |
| Lainnya atau model lokal | alamat API berformat OpenAI | sesuai penyedianya |

Isi `AI_MODEL` dengan nama model dan `AI_API_KEY` dengan API key Anda. Contoh di PowerShell:

```powershell
$env:AI_BASE_URL = "https://api.deepseek.com"
$env:AI_MODEL = "nama-model"
$env:AI_API_KEY = "API key Anda"
```

Bila ketiganya tidak diatur, `agent.py` memakai Claude Code yang sudah login di komputer.

Isi `cv.md` dikirim ke penyedia AI yang dipilih. Jangan tulis nama atau kontak di dalamnya, dan jangan simpan API key di repo.

## Memakai job hunt

1. Ganti `cv.md`, `cv_profil.json`, dan `config.json` di folder `job-hunt` dengan milik Anda. Jangan unggah CV asli ke repo publik.
2. `pip install -r requirements.txt`
3. `python cek_sumber.py` untuk memeriksa apakah situs lowongan bisa dibaca.
4. Pilih cara menjalankannya:
   - **Tanpa AI:** `python cari_lowongan.py`, hasilnya di Excel.
   - **Dengan AI, di Windows:** `python agent.py`, hasilnya di Excel beserta sarannya.
   - **Terjadwal dengan Google Sheet:** pasang `apps_script.gs`, atur `SHEET_URL` dan `SHEET_KUNCI`, lalu jadwalkan `python cloud.py cari`, `python cloud.py nilai`, dan `python cloud.py simpan` secara berurutan.
   - **Dengan AI agent yang bisa menjalankan terminal:** jadwalkan [`prompt.md`](job-hunt/prompt.md).

Script ini untuk pemakaian pribadi dengan jeda antar permintaan. Periksa ketentuan tiap situs sebelum memakainya.

## Memakai pengingat monev

[`prompt.md`](pengingat-monev/prompt.md) hanya berisi instruksi, jadi bisa dipakai di AI mana pun:

- **AI yang punya jadwal dan akses file:** jadwalkan prompt itu. Agent mencari file kerja dan mengingatkan sendiri.
- **AI chat biasa:** pasang pengingat di kalender, lalu tempel prompt itu dan ceritakan kegiatan hari ini.

Untuk mengisi formulir sekali klik, sesuaikan alamat portal dan nama kolom di [`tombol.js`](pengingat-monev/tombol.js), hapus baris komentarnya, jadikan satu baris, dan simpan sebagai bookmark dengan awalan `javascript:`. Tombol ini hanya mengisi, tidak mengirim.

Cara mengisi kolom pada `tombol.js` terinspirasi dari ekstensi browser buatan seorang teman.

## Teknologi

Python, Google Apps Script, JavaScript, API AI berformat OpenAI, draw.io
