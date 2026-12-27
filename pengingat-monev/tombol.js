// Bookmarklet: mengisi tiga kolom laporan dari clipboard. Tidak pernah mengirim laporan.
// Ganti alamat portal di bawah, lalu jadikan satu baris dengan awalan javascript: (lihat README).
(async () => {
  const KOLOM = ["Uraian aktivitas", "Pembelajaran yang diperoleh", "Kendala yang dialami"];
  const url = new URL(location.href);
  const tanggal = url.searchParams.get("date");
  if (url.origin !== "https://portal-laporan.example.com" || !tanggal) {
    alert("Buka dulu formulir laporan harian.");
    return "salah-halaman";
  }
  let teks = "";
  try { teks = await navigator.clipboard.readText(); } catch (e) { teks = ""; }
  if (!/MONEV\s+\d{4}-\d{2}-\d{2}/.test(teks)) {
    teks = prompt("Tempel blok MONEV dari Claude di sini, lalu klik OK:") || "";
  }
  const cocok = teks.match(/MONEV\s+(\d{4}-\d{2}-\d{2})\s*\[Uraian aktivitas\]([\s\S]*?)\[Pembelajaran yang diperoleh\]([\s\S]*?)\[Kendala yang dialami\]([\s\S]*)/);
  if (!cocok) {
    alert("Blok MONEV tidak ditemukan. Salin satu blok utuh dari Claude, lalu coba lagi.");
    return "blok-salah";
  }
  if (cocok[1] !== tanggal) {
    alert("Tanggal tidak sama. Draf untuk " + cocok[1] + ", formulir untuk " + tanggal + ". Tidak ada yang diisi.");
    return "beda-tanggal";
  }
  const isi = cocok.slice(2, 5).map((t) => t.replace(/`{3,}/g, "").replace(/\s+/g, " ").trim());
  const pendek = KOLOM.filter((k, i) => isi[i].length < 100);
  if (pendek.length) {
    alert("Kurang dari 100 karakter: " + pendek.join(", ") + ". Tidak ada yang diisi.");
    return "pendek";
  }
  const rapi = (t) => (t || "").toLowerCase().replace(/[\s*:]+$/, "").replace(/\s+/g, " ").trim();
  const nama = (el) => [
    ...Array.from(el.labels || [], (l) => l.textContent),
    ...(el.getAttribute("aria-labelledby") || "").split(/\s+/).filter(Boolean).map((id) => document.getElementById(id)?.textContent),
    el.getAttribute("aria-label"),
    el.getAttribute("placeholder")
  ].map(rapi);
  const semua = Array.from(document.querySelectorAll("textarea")).filter((el) => !el.disabled && !el.readOnly && el.getClientRects().length);
  const kotak = KOLOM.map((k) => {
    const c = semua.filter((el) => nama(el).includes(rapi(k)));
    return c.length === 1 ? c[0] : null;
  });
  if (kotak.includes(null) || new Set(kotak).size !== 3) {
    alert("Tiga kolom laporan belum terlihat di halaman ini. Tidak ada yang diisi.");
    return "kolom-tidak-ada";
  }
  const terisi = KOLOM.filter((k, i) => kotak[i].value.trim() && kotak[i].value.trim() !== isi[i]);
  if (terisi.length && !confirm("Sudah ada teks di: " + terisi.join(", ") + ". Ganti dengan draf dari Claude?")) {
    return "batal";
  }
  const pasang = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
  kotak.forEach((el, i) => {
    pasang.call(el, isi[i]);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await new Promise((r) => setTimeout(r, 150));
  if (kotak.some((el, i) => el.value !== isi[i])) {
    alert("Sebagian kolom tidak terisi dengan benar. Periksa lagi sebelum mengirim.");
    return "tidak-lengkap";
  }
  alert("Tiga kolom sudah terisi. Periksa isinya, isi kehadiran, centang pernyataan, lalu Simpan dan Kirim.");
  return "terisi";
})();
