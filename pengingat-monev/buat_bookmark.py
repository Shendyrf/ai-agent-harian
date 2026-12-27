"""Mengubah tombol.js menjadi satu baris bookmark di bookmark.txt.

Jalankan: python buat_bookmark.py
"""
from pathlib import Path

DIR = Path(__file__).resolve().parent
kode = (DIR / "tombol.js").read_text(encoding="utf-8")
baris = [b.strip() for b in kode.splitlines() if b.strip() and not b.strip().startswith("//")]
(DIR / "bookmark.txt").write_text("javascript:" + " ".join(baris).replace("%", "%25"), encoding="utf-8")
print("Selesai. Tempel seluruh isi bookmark.txt ke kolom URL bookmark.")
if "portal-laporan.example.com" in kode:
    print("PERHATIAN: alamat portal di tombol.js masih contoh. Ganti dulu, lalu jalankan lagi.")
