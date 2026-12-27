"""Versi cloud: daftar lowongan disimpan di Google Sheets lewat Apps Script (apps_script.gs).

python cloud.py cari     cari lowongan baru, tulis permintaan.md untuk dinilai AI
python cloud.py nilai    minta AI (lihat ai.py) menilai, tulis penilaian.json; lewati bila agent menilai sendiri
python cloud.py simpan   baca penilaian.json buatan AI, tambahkan barisnya ke spreadsheet

Butuh environment variable SHEET_URL dan SHEET_KUNCI. Baris lama di spreadsheet tidak pernah diubah.
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import agent as a
import ai
import cari_lowongan as c

DIR = Path(__file__).resolve().parent
CALON = DIR / "calon.json"
PERMINTAAN = DIR / "permintaan.md"
PENILAIAN = DIR / "penilaian.json"


def sheet(aksi, **isi):
    url, kunci = os.environ.get("SHEET_URL"), os.environ.get("SHEET_KUNCI")
    if not url or not kunci:
        raise SystemExit("GAGAL: SHEET_URL atau SHEET_KUNCI belum diatur di environment cloud.")
    data = json.dumps({"kunci": kunci, "aksi": aksi, **isi}).encode("utf-8")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}), timeout=60) as r:
            h = json.loads(r.read().decode("utf-8"))
    except ValueError:
        raise SystemExit("GAGAL: spreadsheet tidak menjawab dengan benar. Periksa deployment Apps Script (akses: Anyone).")
    except OSError as e:
        raise SystemExit(f"GAGAL menghubungi spreadsheet: {type(e).__name__} {getattr(e, 'code', '')} {getattr(e, 'reason', '')}")
    if not h.get("ok"):
        raise SystemExit(f"GAGAL: {h.get('pesan')}")
    return h


def cari():
    for f in (CALON, PERMINTAAN, PENILAIAN):
        f.unlink(missing_ok=True)
    hari_ini = date.today()
    lama = sheet("baca")["baris"]
    ids = {str(d["ID"]) for d in lama}
    kunci = {c.kunci(str(d["Perusahaan"]), str(d["Posisi"])) for d in lama}
    with ThreadPoolExecutor(4) as ex:
        hasil = list(ex.map(c.ambil, c.daftar_sumber().items()))

    masalah, periksa = [], []
    for nama, jobs, gagal in hasil:
        masalah += gagal
        unik = {j["id"]: j for j in jobs}
        print(f"{nama}: {len(unik)} lowongan terbaca")
        if not unik and not gagal:
            masalah.append(f"{nama}: tidak ada data, mungkin format situs berubah")
        periksa.append([j for j in unik.values()
                        if j["id"] not in ids and c.kunci(j["perusahaan"], j["posisi"]) not in kunci
                        and c.nilai(j, hari_ini)[0] is not None])
    with ThreadPoolExecutor(4) as ex:
        for g in ex.map(c.lengkapi, periksa):
            # Halaman detail Kalibrr menolak server cloud; lowongannya tetap dipakai dengan deskripsi singkat.
            masalah += [x for x in g if "kalibrr.com" not in x]

    baru = {}
    for j in (j for calon in periksa for j in calon):
        skor, alasan = c.nilai(j, hari_ini)
        k = c.kunci(j["perusahaan"], j["posisi"])
        if skor is None:
            print(f"  dibuang: {j['posisi']} | {j['perusahaan']} -> {alasan}")
        elif k not in baru:
            teks = j["teks"] if j["lengkap"] else f"(Hanya deskripsi singkat, syarat lengkap belum terbaca.) {j['teks']}"
            baru[k] = (c.baris(j, skor, alasan, hari_ini), teks)
    calon = sorted(baru.values(), key=lambda x: -x[0]["Skor"])[:a.MAKS_PER_JALAN]
    for m in masalah:
        print("MASALAH", m)
    print(f"LOWONGAN BARU: {len(calon)}" + (f" (dari {len(baru)}, sisanya dinilai lain kali)" if len(baru) > len(calon) else ""))
    if calon:
        CALON.write_text(json.dumps([d for d, _ in calon], ensure_ascii=False), encoding="utf-8")
        PERMINTAAN.write_text(a.susun_permintaan(calon, lama), encoding="utf-8")


def nilai():
    if not PERMINTAAN.exists():
        print("Tidak ada yang perlu dinilai.")
        return
    try:
        hasil = ai.nilai(a.SISTEM, PERMINTAAN.read_text(encoding="utf-8"))
    except (RuntimeError, OSError) as e:
        raise SystemExit(f"GAGAL menilai: {e}")
    PENILAIAN.write_text(json.dumps({"penilaian": hasil}, ensure_ascii=False), encoding="utf-8")
    print(f"DINILAI: {len(hasil)}")


def simpan():
    if not CALON.exists() or not PENILAIAN.exists():
        raise SystemExit("GAGAL: calon.json atau penilaian.json belum ada.")
    calon = [(d, "") for d in json.loads(CALON.read_text(encoding="utf-8"))]
    isi = json.loads(PENILAIAN.read_text(encoding="utf-8"))
    try:
        dinilai = a.terapkan(calon, isi["penilaian"] if isinstance(isi, dict) else isi)
    except (KeyError, TypeError) as e:
        raise SystemExit(f"GAGAL: bentuk penilaian.json salah ({e}).")
    if not dinilai:
        raise SystemExit("GAGAL: tidak ada penilaian yang sah.")
    dinilai.sort(key=lambda d: (a.SARAN.index(d["Saran AI"]), -d["Skor"]))
    h = sheet("tambah", baris=dinilai)
    print(f"DITAMBAHKAN: {h['ditambah']} | sudah ada: {h['dilewati']} | belum dinilai: {len(calon) - len(dinilai)}")
    for d in dinilai:
        print(f"[{d['Saran AI']}, value {d['Job Value']}] {d['Posisi']} | {d['Perusahaan']} | {d['Lokasi']} | {d['Gaji']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    perintah = {"cari": cari, "nilai": nilai, "simpan": simpan}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not perintah:
        raise SystemExit(__doc__)
    perintah()
