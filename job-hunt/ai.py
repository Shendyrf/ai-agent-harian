"""Memanggil AI apa pun yang punya API berformat OpenAI (Gemini, DeepSeek, OpenAI, Claude, atau model lokal).

Atur tiga environment variable (jangan ditulis di kode):
  AI_BASE_URL   alamat API, misalnya https://api.deepseek.com
  AI_MODEL      nama model dari dokumentasi penyedianya
  AI_API_KEY    API key Anda (boleh kosong untuk model lokal)
"""
import json
import os
import re
import urllib.error
import urllib.request

BENTUK = """

Balas hanya dengan JSON tanpa teks lain, persis dengan bentuk ini:
{"penilaian": [{"nomor": 1, "saran": "Lamar|Pertimbangkan|Lewati", "alasan": "...", "persiapan": "...", "job_value": "Tinggi|Sedang|Rendah", "alasan_value": "..."}]}"""
WAJIB = {"nomor", "saran", "alasan", "persiapan", "job_value", "alasan_value"}


def tersedia():
    return bool(os.environ.get("AI_BASE_URL") and os.environ.get("AI_MODEL"))


def nilai(sistem, permintaan):
    """Mengembalikan daftar penilaian. Tidak memakai response_format karena dukungannya berbeda di tiap penyedia."""
    if not tersedia():
        raise RuntimeError("AI_BASE_URL dan AI_MODEL belum diatur")
    data = {"model": os.environ["AI_MODEL"],
            "messages": [{"role": "system", "content": sistem + BENTUK}, {"role": "user", "content": permintaan}]}
    kepala = {"Content-Type": "application/json"}
    if os.environ.get("AI_API_KEY"):
        kepala["Authorization"] = "Bearer " + os.environ["AI_API_KEY"]
    url = os.environ["AI_BASE_URL"].rstrip("/") + "/chat/completions"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(data).encode("utf-8"), kepala), timeout=300) as r:
            teks = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or ""
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"API menjawab {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
    cocok = re.search(r"\{.*\}", teks, re.S)
    try:
        daftar = json.loads(cocok.group(0))["penilaian"]
    except (AttributeError, ValueError, KeyError, TypeError):
        raise RuntimeError("jawaban AI bukan JSON yang diminta")
    return [p for p in daftar if isinstance(p, dict) and WAJIB <= p.keys() and isinstance(p["nomor"], int)]
