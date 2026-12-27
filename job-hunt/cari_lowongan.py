"""Cari lowongan system analyst, saring, nilai, lalu simpan ke lowongan.xlsx.

Jalankan: python cari_lowongan.py
Kriteria diatur di config.json, profil CV di cv_profil.json. Kolom Status dan Catatan di Excel tidak pernah ditimpa.
"""
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

DIR = Path(__file__).resolve().parent
XLSX = DIR / "lowongan.xlsx"
TEKS = DIR / "deskripsi.json"  # deskripsi lengkap, dibaca agent.py
CFG = json.loads((DIR / "config.json").read_text(encoding="utf-8"))
CV = json.loads((DIR / "cv_profil.json").read_text(encoding="utf-8"))
UA = {"User-Agent": "Mozilla/5.0 (compatible; personal-job-search/1.0)"}
JEDA = 1.0  # detik antar permintaan ke situs yang sama

KOLOM = ["Skor", "Posisi", "Perusahaan", "Lokasi", "Cara Kerja", "Gaji", "Syarat Pengalaman",
         "Cocok CV %", "Sudah Sesuai CV", "Belum Ada di CV", "Alasan",
         "Saran AI", "Catatan AI", "Job Value", "Alasan Job Value", "Link", "Sumber", "Tgl Tayang", "Ditemukan", "Terakhir Terlihat",
         "Status", "Catatan", "ID"]
LEBAR = [7, 36, 30, 24, 11, 24, 14, 10, 38, 28, 44, 14, 60, 11, 44, 12, 11, 12, 12, 13, 13, 30, 10]
KOLOM_CV = {"Cocok CV %", "Sudah Sesuai CV", "Belum Ada di CV", "Saran AI", "Catatan AI", "Job Value", "Alasan Job Value"}
STATUS = ["Baru", "Minat", "Dilamar", "Interview", "Offering", "Ditolak", "Lewati"]


# ---------- Pengambilan ----------

def get(url):
    for coba in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if coba:
                raise
            time.sleep(3)


def next_data(teks):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', teks, re.S)
    if not m:
        raise ValueError("format halaman berubah")
    return json.loads(m.group(1))["props"]["pageProps"]


def tgl(v):
    if not v:
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, timezone.utc).date()
    return date.fromisoformat(v[:10])


def bersih(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-") or "job"


def job(**k):
    dasar = dict(teks="", gaji_min=None, gaji_max=None, mata_uang="IDR", periode="bulan",
                 pengalaman=None, fresh=False, tutup=None, lengkap=False)
    return {**dasar, **k}


def p_kalibrr(teks):
    for j in json.loads(teks)["jobs"]:
        alamat = ((j.get("google_location") or {}).get("address_components") or {})
        cara = "Remote" if j["is_work_from_home"] else "Hybrid" if j["is_hybrid"] else "Onsite"
        yield job(id=f"kalibrr:{j['id']}", sumber="Kalibrr", posisi=j["name"],
                  perusahaan=j["company_name"], cara=cara,
                  lokasi=", ".join(x for x in (alamat.get("city"), alamat.get("region")) if x),
                  fulltime=(j.get("tenure") or "").lower() == "full time",
                  gaji_min=j.get("base_salary"), gaji_max=j.get("maximum_salary"),
                  mata_uang=j.get("salary_currency") or "IDR",
                  periode=j.get("salary_interval") or "bulan",
                  fresh=bool(j.get("is_open_to_fresh_grads")), teks=bersih(j.get("description")),
                  tayang=tgl(j.get("activation_date")), tutup=tgl(j.get("application_end_date")),
                  link=f"https://www.kalibrr.com/c/{j['company']['code']}/jobs/{j['id']}/{j['slug']}")


def p_glints(teks):
    for j in next_data(teks)["initialJobs"]["jobsInPage"]:
        if j["status"] != "OPEN" or j.get("fraudReportFlag"):
            continue
        lok = j.get("location") or {}
        nama = [lok.get("formattedName")] + [p.get("formattedName") for p in lok.get("parents") or []]
        gaji = next((s for s in j.get("salaries") or [] if s["salaryType"] == "BASIC"), {})
        yield job(id=f"glints:{j['id']}", sumber="Glints", posisi=j["title"],
                  perusahaan=(j.get("company") or {}).get("name") or "-",
                  cara={"REMOTE": "Remote", "HYBRID": "Hybrid"}.get(j["workArrangementOption"], "Onsite"),
                  lokasi=", ".join(x for x in nama if x and x != "Indonesia"),
                  fulltime=j["type"] == "FULL_TIME",
                  gaji_min=gaji.get("minAmount"), gaji_max=gaji.get("maxAmount"),
                  mata_uang=gaji.get("CurrencyCode") or "IDR",
                  periode=gaji.get("salaryMode") or "bulan", pengalaman=j.get("minYearsOfExperience"),
                  teks=" ".join(s["skill"]["name"] for s in j.get("skills") or []),
                  tayang=tgl(j.get("updatedAt") or j.get("createdAt")),
                  link=f"https://glints.com/id/opportunities/jobs/{slug(j['title'])}/{j['id']}")


def p_dealls(teks):
    for q in next_data(teks)["dehydratedState"]["queries"]:
        if "explore-job" not in str(q["queryKey"][0]):
            continue
        for hal in q["state"]["data"]["pages"]:
            for j in hal["docs"]:
                gaji = j.get("salaryRange") or {}
                yield job(id=f"dealls:{j['id']}", sumber="Dealls", posisi=j["role"],
                          perusahaan=j["company"]["name"],
                          cara={"remote": "Remote", "hybrid": "Hybrid"}.get(j.get("workplaceType"), "Onsite"),
                          lokasi=(j.get("city") or {}).get("name") or "",
                          fulltime="fullTime" in (j.get("employmentTypes") or []),
                          gaji_min=gaji.get("start"), gaji_max=gaji.get("end"),
                          tayang=tgl(j.get("latestUpdatedAt") or j.get("publishedAt")),
                          link=f"https://dealls.com/loker/{j['slug']}~{j['company']['slug']}")


def p_himalayas(teks):
    for j in json.loads(teks)["jobs"]:
        batas = j.get("locationRestrictions") or []
        if batas and "Indonesia" not in batas:
            continue
        senior = " ".join(j.get("seniority") or [])
        teks = bersih(j.get("description"))
        # Himalayas melabeli semua lowongan remote; percaya hanya bila deskripsinya menyebutnya.
        pasti = re.search(r"\bremote|work from home|\bwfh\b|\bwfa\b", f"{j['title']} {teks}", re.I)
        if re.search("senior|manager|director|executive", senior, re.I):
            continue
        yield job(id=f"himalayas:{j['guid']}", sumber="Himalayas", posisi=j["title"],
                  perusahaan=j["companyName"], cara="Remote" if pasti else "Remote?",
                  lokasi="Indonesia" if batas == ["Indonesia"] else "Global",
                  fulltime=j["employmentType"] == "Full Time", fresh="Entry-level" in senior,
                  gaji_min=j.get("minSalary"), gaji_max=j.get("maxSalary"),
                  mata_uang=j.get("currency") or "IDR", periode=j.get("salaryPeriod") or "",
                  teks=teks, lengkap=True, tayang=tgl(j.get("pubDate")),
                  tutup=tgl(j.get("expiryDate")), link=j["guid"])


def daftar_sumber():
    q = [urllib.parse.quote(k) for k in CFG["kata_kunci"]]
    return {
        "Kalibrr": (p_kalibrr, [f"https://www.kalibrr.com/kjs/job_board/search?limit=50&offset=0&text={k}&country=Indonesia" for k in q]),
        "Glints": (p_glints, [f"https://glints.com/id/find-jobs/{h}" for h in CFG["halaman_glints"]]),
        "Dealls": (p_dealls, [f"https://dealls.com/?searchJob={k}" for k in q]),
        "Himalayas": (p_himalayas, [f"https://himalayas.app/jobs/api/search?q={k}&country=ID" for k in q]),
    }


def ambil(item):
    nama, (parser, urls) = item
    hasil, gagal = [], []
    for i, u in enumerate(urls):
        if i:
            time.sleep(JEDA)
        try:
            hasil += list(parser(get(u)))
        except Exception as e:
            gagal.append(f"{nama}: {u} -> {type(e).__name__}: {e}")
    return nama, hasil, gagal


def teks_blok(s):
    try:
        d = json.loads(s or "")
    except ValueError:
        return bersih(s)
    if isinstance(d, dict) and "blocks" in d:
        return ". ".join(b["text"].strip() for b in d["blocks"] if (b.get("text") or "").strip())
    return bersih(s)


def baca_detail(j):
    """Isi j['teks'] dengan deskripsi dan kualifikasi lengkap dari halaman lowongan."""
    props = next_data(get(j["link"]))
    if j["sumber"] == "Glints":
        teks = teks_blok(props["initialData"]["data"]["descriptionJsonString"])
    elif j["sumber"] == "Kalibrr":
        teks = bersih(f"{props['job'].get('description')} . {props['job'].get('qualifications')}")
    else:  # Dealls
        data = next(q["state"]["data"] for q in props["dehydratedState"]["queries"]
                    if isinstance(q["state"]["data"], dict) and "requirements" in q["state"]["data"])
        teks = bersih(f"{data.get('responsibilities')} . {data['requirements']}")
    if len(teks) < 50:
        raise ValueError("deskripsi kosong")
    j["teks"], j["lengkap"] = teks, True


def lengkapi(jobs):
    gagal = []
    for i, j in enumerate([j for j in jobs if not j["lengkap"]]):
        if i:
            time.sleep(JEDA)
        try:
            baca_detail(j)
        except Exception as e:
            gagal.append(f"detail {j['link']} -> {type(e).__name__}: {e}")
    return gagal


# ---------- Penyaringan dan penilaian ----------

UTAMA = re.compile(r"\bsystems?\s*(&|and)?\s*(business\s*)?analy|analis\s+sistem|business\s+systems?\s+analy|system\s+analis", re.I)
DEKAT = re.compile(r"\b(it|technical|functional|erp)\b.*\banaly", re.I)
BISNIS = re.compile(r"\bbusiness\s+(process\s+)?analy|analis\s+bisnis", re.I)  # dibuang, kecuali judul gabungan system analyst
SENIOR = re.compile(r"\b(senior|sr|lead|leader|manager|head|supervisor|spv|principal|expert|director|chief|vp)\b", re.I)
MAGANG = re.compile(r"\b(intern|internship|magang|freelance|part[- ]?time)\b", re.I)
TAHUN = re.compile(r"(\d{1,2})\s*(?:\+|(?:-|–|to|sampai|hingga)\s*\d{1,2}\s*\+?)?[\s-]*(?:years?|yrs?|tahun)", re.I)


def syarat_tahun(j):
    # Kolom pengalaman di situs sering lebih rendah dari deskripsinya, jadi ambil yang terbesar.
    # Hanya angka tahun yang kalimatnya membahas pengalaman.
    angka = [int(m.group(1)) for m in TAHUN.finditer(j["teks"])
             if re.search(r"experience|pengalaman", j["teks"][max(0, m.start() - 70):m.end() + 110], re.I)]
    angka = [a for a in angka if a <= 15]
    if j["pengalaman"] is not None:
        angka.append(j["pengalaman"])
    if angka:
        return max(angka)
    return 0 if j["fresh"] else None


def cocokkan_cv(teks):
    """Kembalikan (persen, sesuai, belum, sebab gugur)."""
    ada = lambda pola: re.search(pola, teks, re.I)
    for sebab, pola in CV["gugur"].items():
        if ada(pola):
            return 0, [], [], sebab
    sesuai = [k for k, pola in CV["punya"].items() if ada(pola)]
    belum = [k for k, (pola, _) in CV["belum"].items() if ada(pola)]
    kurang = sum(CV["belum"][k][1] for k in belum)
    persen = round(100 * len(sesuai) / ((len(sesuai) + kurang) or 1))
    if len(set(sesuai) & set(CV["inti"])) < CV["min_inti"]:
        return persen, sesuai, belum, "isi pekerjaan bukan system analyst"
    if persen < CV["min_cocok_persen"]:
        return persen, sesuai, belum, "kecocokan CV rendah"
    return persen, sesuai, belum, None


def bulanan_idr(j):
    return j["mata_uang"] == "IDR" and str(j["periode"]).lower() in ("bulan", "month", "monthly")


def nilai(j, hari_ini):
    """Kembalikan (skor, alasan) atau (None, sebab dibuang)."""
    judul = j["posisi"]
    if any(a in j["perusahaan"].lower() for a in CFG["abaikan_perusahaan"]):
        return None, "perusahaan diabaikan"
    if UTAMA.search(judul):
        skor, alasan = 15, ["posisi system analyst"]
    elif BISNIS.search(judul):
        return None, "business analyst"
    elif DEKAT.search(judul):
        skor, alasan = 10, ["posisi serumpun"]
    else:
        return None, "posisi tidak relevan"
    if SENIOR.search(judul):
        return None, "level senior"
    if not j["fulltime"] or MAGANG.search(judul):
        return None, "bukan full time"

    lok = j["lokasi"].lower()
    if j["cara"] == "Remote":
        skor += 25
        alasan.append("remote")
    elif j["cara"] == "Remote?":
        skor += 11
        alasan.append("remote belum pasti, cek lokasi kerjanya")
    elif any(w in lok for w in CFG["wilayah_bandung"]):
        skor += 23 if j["cara"] == "Hybrid" else 20
        alasan.append(f"Bandung {j['cara'].lower()}")
    elif any(w in lok for w in CFG["wilayah_jakarta"]):
        skor += 14 if j["cara"] == "Hybrid" else 11
        alasan.append(f"Jakarta {j['cara'].lower()}")
    else:
        return None, "lokasi di luar target"

    umur = (hari_ini - j["tayang"]).days if j["tayang"] else None
    if j["tutup"] and j["tutup"] < hari_ini:
        return None, "sudah ditutup"
    if umur is not None and umur > CFG["maks_umur_lowongan_hari"]:
        return None, "lowongan lama"

    th = j["tahun"] = syarat_tahun(j)
    if th is None:
        skor += 6
        alasan.append("syarat pengalaman tidak tertulis, cek dulu")
    elif th > CFG["maks_syarat_pengalaman_tahun"]:
        return None, "syarat pengalaman terlalu tinggi"
    else:
        skor += {0: 15, 1: 12}.get(th, 6)
        alasan.append("terbuka untuk pemula" if th == 0 else f"minta {th} tahun")

    atas = j["gaji_max"] or j["gaji_min"]
    if atas and bulanan_idr(j):
        if atas < CFG["gaji_minimum"]:
            return None, "gaji di bawah minimum"
        if (j["gaji_min"] or 0) >= CFG["gaji_minimum"]:
            skor += 5
            alasan.append("gaji di atas minimum")
        else:
            alasan.append("batas bawah gaji di bawah minimum" if j["gaji_min"] else "batas bawah gaji tidak ditulis")
    if umur is not None and umur <= 14:
        skor += 5
        alasan.append("baru tayang")
    j["cv"] = (None, [], [])
    if j["lengkap"]:
        persen, sesuai, belum, gugur = cocokkan_cv(j["teks"])
        if gugur:
            return None, gugur
        j["cv"] = (persen, sesuai, belum)
        skor += round(35 * persen / 100)
        alasan += [k for k, pola in CV["perhatian"].items() if re.search(pola, j["teks"], re.I)]
    else:
        skor += 15
        alasan.append("deskripsi belum terbaca, kecocokan CV belum dinilai")
    return skor, "; ".join(alasan)


def kunci(perusahaan, posisi):
    p = re.sub(r"\b(pt|tbk|cv|persero|indonesia)\b", "", perusahaan.lower())
    return re.sub(r"[^a-z0-9]", "", p) + "|" + re.sub(r"[^a-z0-9]", "", posisi.lower())


def teks_gaji(j):
    a, b = j["gaji_min"], j["gaji_max"]
    if not (a or b):
        return "Tidak ditulis"
    angka = " - ".join(f"{int(x):,}".replace(",", ".") for x in (a, b) if x)
    if not (a and b):
        angka = ("mulai " if a else "maks. ") + angka
    return f"{j['mata_uang']} {angka}" + ("" if bulanan_idr(j) else f" ({j['periode']})")


def baris(j, skor, alasan, hari_ini):
    """Satu baris tabel untuk lowongan yang lolos. Kolom AI diisi belakangan."""
    th = j["tahun"]
    persen, sesuai, belum = j["cv"]
    return dict(zip(KOLOM, [skor, j["posisi"], j["perusahaan"], j["lokasi"], j["cara"], teks_gaji(j),
                            "Tidak ditulis" if th is None else "Pemula" if th == 0 else f"{th} tahun",
                            persen, ", ".join(sesuai), ", ".join(belum) or ("-" if j["lengkap"] else ""),
                            alasan, None, None, None, None, j["link"], j["sumber"],
                            j["tayang"].isoformat() if j["tayang"] else "", hari_ini.isoformat(),
                            hari_ini.isoformat(), "Baru", "", j["id"]]))


# ---------- Excel ----------

def baca_lama():
    if not XLSX.exists():
        return []
    ws = load_workbook(XLSX)["Lowongan"]
    kepala = [c.value for c in ws[1]]
    hilang = set(KOLOM) - set(kepala) - KOLOM_CV
    if hilang:
        raise SystemExit(f"Kolom hilang di {XLSX.name}: {sorted(hilang)}. File tidak diubah.")
    baris = []
    for r in ws.iter_rows(min_row=2):
        d = {k: c.value for k, c in zip(kepala, r)}
        if d.get("ID"):
            link = r[kepala.index("Link")]
            d["Link"] = link.hyperlink.target if link.hyperlink else link.value
            baris.append(d)
    return baris


def tulis(baris):
    wb = Workbook()
    ws = wb.active
    ws.title = "Lowongan"
    ws.append(KOLOM)
    for c, w in zip(ws[1], LEBAR):
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3864")
        ws.column_dimensions[c.column_letter].width = w
    for d in baris:
        ws.append([None] * len(KOLOM))
        n = ws.max_row
        for i, k in enumerate(KOLOM, 1):
            c = ws.cell(n, i)
            c.value = d.get(k)
            if isinstance(c.value, str):
                c.data_type = "s"  # teks dari situs tidak boleh menjadi rumus
            c.alignment = Alignment(vertical="top", wrap_text=k in ("Posisi", "Perusahaan", "Lokasi", "Sudah Sesuai CV", "Belum Ada di CV", "Alasan", "Catatan AI", "Alasan Job Value", "Catatan"))
            if k == "Link" and d.get(k):
                c.value, c.hyperlink = "Buka", d[k]
                c.font = Font(color="0563C1", underline="single")
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUS) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    huruf = {k: get_column_letter(i) for i, k in enumerate(KOLOM, 1)}
    dv.add(f"{huruf['Status']}2:{huruf['Status']}{max(ws.max_row, 2) + 200}")
    ws.column_dimensions[huruf["ID"]].hidden = True
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{huruf['ID']}{ws.max_row}"
    sementara = XLSX.with_suffix(".tmp.xlsx")
    wb.save(sementara)
    try:
        if XLSX.exists():
            shutil.copy2(XLSX, DIR / "lowongan.cadangan.xlsx")
        os.replace(sementara, XLSX)
    except PermissionError:
        sementara.unlink(missing_ok=True)
        raise SystemExit("lowongan.xlsx sedang dibuka. Tutup Excel lalu jalankan lagi.")


def tersentuh(d):
    """Baris yang sudah diberi status atau catatan tidak pernah dihapus."""
    return d["Status"] not in ("Baru", None) or bool(d["Catatan"])


def main():
    hari_ini = date.today()
    if XLSX.exists():
        try:
            open(XLSX, "r+b").close()
        except PermissionError:
            raise SystemExit("lowongan.xlsx sedang dibuka. Tutup Excel lalu jalankan lagi.")
    # Business analyst murni dihapus dari Excel, kecuali yang sudah disentuh.
    lama = [d for d in baca_lama()
            if tersentuh(d) or UTAMA.search(d["Posisi"]) or not BISNIS.search(d["Posisi"])]
    with ThreadPoolExecutor(4) as ex:
        hasil = list(ex.map(ambil, daftar_sumber().items()))

    per_id = {d["ID"]: d for d in lama}
    per_kunci = {kunci(d["Perusahaan"], d["Posisi"]): d for d in lama}
    cari = lambda j: per_id.get(j["id"]) or per_kunci.get(kunci(j["perusahaan"], j["posisi"]))
    dibuang, baru, hapus, gagal, periksa = {}, [], set(), [], []

    # Tahap 1: saringan dasar. Hanya yang lolos dan belum pernah dinilai yang dibuka halamannya.
    for nama, jobs, g in hasil:
        gagal += g
        unik = {j["id"]: j for j in jobs}
        print(f"{nama}: {len(unik)} lowongan terbaca")
        if not unik and not g:
            gagal.append(f"{nama}: tidak ada data, mungkin format situs berubah")
        calon = []
        for j in unik.values():
            skor, alasan = nilai(j, hari_ini)
            if skor is None and not j["lengkap"]:
                dibuang[alasan] = dibuang.get(alasan, 0) + 1
                continue
            ada = cari(j)
            if ada and ada.get("Cocok CV %") is not None:
                ada["Terakhir Terlihat"] = hari_ini.isoformat()
                continue
            calon.append(j)
        periksa.append(calon)
    with ThreadPoolExecutor(4) as ex:
        for g in ex.map(lengkapi, periksa):
            gagal += g

    # Tahap 2: bandingkan syarat lengkap dengan CV.
    for j in (j for calon in periksa for j in calon):
        skor, alasan = nilai(j, hari_ini)
        ada = cari(j)
        if skor is None:
            dibuang[alasan] = dibuang.get(alasan, 0) + 1
            if ada and tersentuh(ada):
                ada["Alasan"] = f"Tidak lolos filter: {alasan}"
            elif ada and ada["ID"] == j["id"]:
                hapus.add(ada["ID"])
            if j["lengkap"] and (UTAMA.search(j["posisi"]) or DEKAT.search(j["posisi"])) and alasan != "business analyst":
                print(f"  dibuang: {j['posisi']} | {j['perusahaan']} -> {alasan}")
            continue
        d = baris(j, skor, alasan, hari_ini)
        if ada:
            ada.update({k: v for k, v in d.items() if k not in ("ID", "Link", "Sumber", "Ditemukan", "Status", "Catatan")})
            hapus.discard(ada["ID"])
        else:
            baru.append(d)
            per_id[d["ID"]] = per_kunci[kunci(d["Perusahaan"], d["Posisi"])] = d

    semua = sorted((d for d in lama + baru if d["ID"] not in hapus),
                   key=lambda d: (str(d["Ditemukan"]), d["Skor"] or 0), reverse=True)
    if semua or lama:
        tulis(semua)
    teks = json.loads(TEKS.read_text(encoding="utf-8")) if TEKS.exists() else {}
    for j in (j for calon in periksa for j in calon if j["lengkap"]):
        ada = cari(j)
        teks[ada["ID"] if ada else j["id"]] = j["teks"]
    ids = {d["ID"] for d in semua}
    TEKS.write_text(json.dumps({k: v for k, v in teks.items() if k in ids}, ensure_ascii=False), encoding="utf-8")
    print("Disaring:", ", ".join(f"{k} {v}" for k, v in sorted(dibuang.items(), key=lambda x: -x[1])))
    print(f"Baru: {len(baru)} | Dihapus: {len(hapus)} | Total di Excel: {len(semua)}")
    for d in sorted(baru, key=lambda d: -d["Skor"])[:15]:
        print(f"  {d['Skor']:>3}  {d['Posisi']} | {d['Perusahaan']} | {d['Lokasi']} | {d['Cara Kerja']} | {d['Gaji']} | CV {d['Cocok CV %']}%\n       {d['Link']}")
    for g in gagal:
        print("GAGAL", g)
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
