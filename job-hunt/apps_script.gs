/** @OnlyCurrentDoc */

/**
 * Jembatan agent job hunt ke spreadsheet ini.
 * Dari luar hanya bisa dua hal: membaca daftar dan menambah baris baru.
 * Jalankan siapkan() satu kali, lalu Deploy sebagai Web app.
 */
const NAMA_SHEET = 'Lowongan';
const KOLOM_ANGKA = ['Skor', 'Cocok CV %'];
const NILAI_AWAL = {};

function siapkan() {
  const sh = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(NAMA_SHEET);
  if (!sh) throw new Error('Sheet "' + NAMA_SHEET + '" tidak ditemukan.');
  let kepala = bacaKepala_(sh);
  if (kepala.indexOf('Job Value') < 0) {
    const k = kepala.indexOf('Catatan AI') + 1;
    if (!k) throw new Error('Kolom "Catatan AI" tidak ditemukan.');
    sh.insertColumnsAfter(k, 2);
    sh.getRange(1, k + 1, 1, 2).setValues([['Job Value', 'Alasan Job Value']]);
    sh.setColumnWidth(k + 1, 90);
    sh.setColumnWidth(k + 2, 320);
    kepala = bacaKepala_(sh);
    const id = kepala.indexOf('ID');
    if (sh.getLastRow() > 1) {
      const data = sh.getRange(2, id + 1, sh.getLastRow() - 1, 1).getValues();
      sh.getRange(2, k + 1, data.length, 2).setValues(data.map(function (r) { return NILAI_AWAL[r[0]] || ['', '']; }));
    }
  }
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('KUNCI')) p.setProperty('KUNCI', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  Logger.log('Selesai. SHEET_KUNCI = ' + p.getProperty('KUNCI'));
}

function doPost(e) {
  let q;
  try { q = JSON.parse(e.postData.contents); } catch (x) { return jawab_({ ok: false, pesan: 'permintaan tidak terbaca' }); }
  const kunci = PropertiesService.getScriptProperties().getProperty('KUNCI');
  if (!kunci || q.kunci !== kunci) return jawab_({ ok: false, pesan: 'kunci salah' });
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(20000)) return jawab_({ ok: false, pesan: 'spreadsheet sedang dipakai, coba lagi' });
  try {
    const sh = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(NAMA_SHEET);
    if (q.aksi === 'baca') return jawab_({ ok: true, baris: baca_(sh) });
    if (q.aksi === 'tambah') return jawab_(tambah_(sh, q.baris));
    return jawab_({ ok: false, pesan: 'aksi tidak dikenal' });
  } catch (x) {
    return jawab_({ ok: false, pesan: String(x.message || x) });
  } finally {
    lock.releaseLock();
  }
}

function baca_(sh) {
  const kepala = bacaKepala_(sh);
  const perlu = ['ID', 'Posisi', 'Perusahaan', 'Status', 'Catatan'];
  const letak = perlu.map(function (k) {
    const i = kepala.indexOf(k);
    if (i < 0) throw new Error('Kolom "' + k + '" tidak ditemukan');
    return i;
  });
  if (sh.getLastRow() < 2) return [];
  return sh.getRange(2, 1, sh.getLastRow() - 1, kepala.length).getValues()
    .filter(function (r) { return r[letak[0]]; })
    .map(function (r) {
      const o = {};
      perlu.forEach(function (k, i) { o[k] = String(r[letak[i]]); });
      return o;
    });
}

function tambah_(sh, baris) {
  if (!Array.isArray(baris) || !baris.length || baris.length > 20) throw new Error('jumlah baris harus 1 sampai 20');
  const kepala = bacaKepala_(sh);
  const ada = {};
  baca_(sh).forEach(function (d) { ada[d.ID] = true; });
  const baru = baris.filter(function (d) {
    if (!d || !d.ID || ada[d.ID]) return false;
    ada[d.ID] = true;
    return true;
  });
  if (baru.length) {
    const adaIsi = sh.getLastRow() > 1;
    sh.insertRowsAfter(1, baru.length);           // lowongan terbaru selalu di atas
    const area = sh.getRange(2, 1, baru.length, kepala.length);
    if (adaIsi) {
      const contoh = sh.getRange(2 + baru.length, 1, 1, kepala.length);
      contoh.copyTo(area, SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);
      contoh.copyTo(area, SpreadsheetApp.CopyPasteType.PASTE_DATA_VALIDATION, false);
    }
    area.setNumberFormats(baru.map(function () {
      return kepala.map(function (k) { return KOLOM_ANGKA.indexOf(k) < 0 ? '@' : '0'; });
    }));
    area.setValues(baru.map(function (d) {
      return kepala.map(function (k) { return k === 'Link' ? '' : aman_(d[k]); });
    }));
    const l = kepala.indexOf('Link');
    if (l >= 0) baru.forEach(function (d, i) {
      if (/^https:\/\//.test(d.Link || '')) {
        sh.getRange(2 + i, l + 1).setRichTextValue(SpreadsheetApp.newRichTextValue().setText('Buka').setLinkUrl(d.Link).build());
      }
    });
  }
  return { ok: true, ditambah: baru.length, dilewati: baris.length - baru.length };
}

/** Teks dari situs lowongan tidak boleh menjadi rumus. */
function aman_(v) {
  if (v === null || v === undefined) return '';
  if (typeof v === 'number') return v;
  const s = String(v).slice(0, 5000);
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function bacaKepala_(sh) {
  return sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0].map(String);
}

function jawab_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
