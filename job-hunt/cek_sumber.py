"""Uji apakah keempat situs lowongan bisa dibaca dari komputer ini. Tidak menulis file apa pun.

Jalankan: python cek_sumber.py     (exit 0 = semua terbaca, 1 = ada yang gagal)
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import cari_lowongan as c


def cek(item):
    nama, (parser, urls) = item
    _, jobs, gagal = c.ambil((nama, (parser, urls[:1])))
    if gagal:
        return False, f"{nama}: GAGAL {gagal[0]}"
    if not jobs:
        return False, f"{nama}: GAGAL halaman terbuka tetapi tidak ada lowongan terbaca"
    if not jobs[0]["lengkap"]:  # situs yang deskripsinya ada di halaman terpisah
        galat = c.lengkapi(jobs[:1])
        if galat:
            return False, f"{nama}: daftar terbaca ({len(jobs)}), GAGAL {galat[0]}"
    return True, f"{nama}: OK, {len(jobs)} lowongan, deskripsi {len(jobs[0]['teks'])} karakter"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(4) as ex:
        hasil = list(ex.map(cek, c.daftar_sumber().items()))
    for _, teks in hasil:
        print(teks)
    berhasil = sum(ok for ok, _ in hasil)
    print(f"Hasil: {berhasil} dari {len(hasil)} situs terbaca")
    sys.exit(0 if berhasil == len(hasil) else 1)
