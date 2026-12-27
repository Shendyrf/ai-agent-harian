"""Agent pencari kerja: cari lowongan, minta AI menilai yang baru, simpan ke Excel, beri notifikasi.

Jalankan: python agent.py
Penyedia AI diatur lewat environment variable (lihat ai.py). Bila tidak diatur, dipakai Claude Code
yang sudah login di komputer ini. Membaca situs dan menulis Excel tetap dikerjakan script. Agent tidak pernah melamar.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import ai
import cari_lowongan as c

DIR = Path(__file__).resolve().parent
LOG = DIR / "agent.log"
MODEL = "sonnet"
MAKS_PER_JALAN = 10
SARAN = ["Lamar", "Pertimbangkan", "Lewati"]

VALUE = ["Tinggi", "Sedang", "Rendah"]
SISTEM = (DIR / "panduan_nilai.md").read_text(encoding="utf-8")

SKEMA = {
    "type": "object", "required": ["penilaian"], "additionalProperties": False,
    "properties": {"penilaian": {"type": "array", "items": {
        "type": "object", "required": ["nomor", "saran", "alasan", "persiapan", "job_value", "alasan_value"], "additionalProperties": False,
        "properties": {"nomor": {"type": "integer"}, "saran": {"type": "string", "enum": SARAN},
                       "alasan": {"type": "string"}, "persiapan": {"type": "string"},
                       "job_value": {"type": "string", "enum": VALUE}, "alasan_value": {"type": "string"}}}}},
}


def catat(teks):
    print(teks)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {teks}\n")


def notifikasi(judul, isi):
    """Notifikasi Windows. Teks dikirim lewat environment supaya tidak dibaca sebagai perintah."""
    ps = r"""
[void][Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]
[void][Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom,ContentType=WindowsRuntime]
$e = { param($t) [Security.SecurityElement]::Escape($t) }
$x = New-Object Windows.Data.Xml.Dom.XmlDocument
$x.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$(& $e $env:JH_JUDUL)</text><text>$(& $e $env:JH_ISI)</text></binding></visual></toast>")
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show((New-Object Windows.UI.Notifications.ToastNotification $x))
"""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=30,
                           capture_output=True, env={**os.environ, "JH_JUDUL": judul, "JH_ISI": isi})
        if r.returncode or r.stderr:
            catat("Notifikasi gagal: " + r.stderr.decode("utf-8", "replace")[:200])
    except Exception as e:
        catat(f"Notifikasi gagal: {e}")


def ambil_teks(d, simpanan):
    if d["ID"] in simpanan:
        return simpanan[d["ID"]]
    j = {"link": d["Link"], "sumber": d["Sumber"]}
    c.baca_detail(j)
    return j["teks"]


def susun_permintaan(calon, semua):
    riwayat = [f"- {d['Posisi']} di {d['Perusahaan']}: {d['Status']}" + (f" ({d['Catatan']})" if d["Catatan"] else "")
               for d in semua if c.tersentuh(d)][:20]
    bagian = [f"<cv>\n{(DIR / 'cv.md').read_text(encoding='utf-8')}\n</cv>",
              "<riwayat_keputusan>\n" + ("\n".join(riwayat) or "Belum ada.") + "\n</riwayat_keputusan>"]
    for n, (d, teks) in enumerate(calon, 1):
        isi = "\n".join([f"Posisi: {d['Posisi']}", f"Perusahaan: {d['Perusahaan']}",
                         f"Lokasi: {d['Lokasi']} ({d['Cara Kerja']})", f"Gaji: {d['Gaji']}",
                         f"Pengalaman terbaca: {d['Syarat Pengalaman']}", f"Deskripsi: {teks[:6000]}"])
        bagian.append(f'<lowongan nomor="{n}">\n{isi.replace("</lowongan", "< /lowongan")}\n</lowongan>')
    bagian.append(f"Nilai ke-{len(calon)} lowongan di atas, masing-masing satu kali.")
    return "\n\n".join(bagian)


def panggil_claude(permintaan):
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("perintah claude tidak ditemukan")
    # Tanpa variabel ini Claude Code memakai login langganan, bukan API key berbayar.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ANTHROPIC_", "CLAUDE"))}
    with tempfile.TemporaryDirectory() as kosong:
        r = subprocess.run(
            [exe, "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--model", MODEL,
             "--tools", "WebSearch", "--allowedTools", "WebSearch", "--system-prompt", SISTEM,
             "--output-format", "json", "--json-schema", json.dumps(SKEMA)],
            input=permintaan, capture_output=True, text=True, encoding="utf-8", env=env, cwd=kosong, timeout=600)
    try:
        h = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"keluaran tidak terbaca (exit {r.returncode}): {(r.stderr or r.stdout)[:300]}")
    if h.get("is_error") or not h.get("structured_output"):
        raise RuntimeError(f"Claude gagal: {h.get('subtype')} {str(h.get('result'))[:300]}")
    return h


def minta_nilai(permintaan):
    if ai.tersedia():
        return ai.nilai(SISTEM, permintaan)
    return panggil_claude(permintaan)["structured_output"]["penilaian"]


def terapkan(calon, penilaian):
    """Isi kolom AI. Nomor yang tidak dikenal atau ganda diabaikan; yang terlewat dinilai lain kali."""
    selesai = []
    for p in penilaian:
        n = p["nomor"]
        if not 1 <= n <= len(calon) or p["saran"] not in SARAN or p["job_value"] not in VALUE or n in selesai:
            continue
        d = calon[n - 1][0]
        d["Saran AI"] = p["saran"]
        d["Catatan AI"] = f"{p['alasan']} Persiapan: {p['persiapan']}"
        d["Job Value"] = p["job_value"]
        d["Alasan Job Value"] = p["alasan_value"]
        selesai.append(n)
    return [calon[n - 1][0] for n in selesai]


def main():
    kode = c.main()  # berhenti sendiri bila Excel sedang dibuka
    if kode:
        catat("Sebagian sumber gagal dibaca; lanjut dengan yang ada.")
    semua = c.baca_lama()
    antre = sorted((d for d in semua if not (d.get("Saran AI") and d.get("Job Value")) and d["Status"] in ("Baru", None)),
                   key=lambda d: -(d["Skor"] or 0))[:MAKS_PER_JALAN]
    if not antre:
        catat("Tidak ada lowongan baru; AI tidak dipanggil.")
        return kode
    simpanan = json.loads(c.TEKS.read_text(encoding="utf-8")) if c.TEKS.exists() else {}
    calon = []
    for d in antre:
        try:
            calon.append((d, ambil_teks(d, simpanan)))
        except Exception as e:
            catat(f"Deskripsi gagal dibaca: {d['Posisi']} | {d['Perusahaan']} -> {e}")
    if not calon:
        return 1

    dinilai = terapkan(calon, minta_nilai(susun_permintaan(calon, semua)))
    c.tulis(semua)

    catat(f"Dinilai {len(dinilai)} dari {len(calon)}")
    lamar = [d for d in dinilai if d["Saran AI"] == "Lamar"]
    for d in dinilai:
        print(f"[{d['Saran AI']}, value {d['Job Value']}: {d['Alasan Job Value']}] {d['Posisi']} | {d['Perusahaan']}\n    {d['Catatan AI']}")
    notifikasi(f"{len(dinilai)} lowongan baru dinilai, {len(lamar)} disarankan dilamar",
               ", ".join(d["Perusahaan"] for d in lamar[:3]) or "Buka lowongan.xlsx untuk melihatnya.")
    return kode


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            catat(e.code)
            notifikasi("Pencarian lowongan tidak jalan", e.code)
            sys.exit(1)
        raise
    except Exception as e:
        catat(f"GAGAL {type(e).__name__}: {e}")
        notifikasi("Agent lowongan gagal", "Lihat agent.log untuk penyebabnya.")
        sys.exit(1)
