# TODO — Perbaikan Bug Kritis pertaCLI

Daftar bug yang ditemukan saat analisa codebase, diurutkan dari dampak terbesar.
Semua sudah diverifikasi dengan eksekusi langsung kecuali yang ditandai.

---

## [x] 1. KRITIS — Laporan keuangan salah hari (mismatch timezone UTC vs lokal) — SELESAI

**Dampak:** Omzet, laba kotor, dan laba bersih harian salah untuk setiap
transaksi yang terjadi antara 00:00–07:00 WIB. Angka bocor ke laporan hari
sebelumnya. Untuk aplikasi keuangan, ini fatal.

**Akar masalah:**
- `src/database/schema.py` — 7 kolom `created_at`/`applied_at` pakai default
  `strftime('%Y-%m-%d %H:%M:%S', 'now')`. `'now'` di SQLite selalu **UTC**.
- `src/services/report.py:158-159`, `181-182`, `508-512` — filter laporan
  membangun rentang tanggal dari waktu **lokal** (Python `date`).
- `main.py` — input tanggal user juga lokal.

**Bukti:** Mesin di UTC+7. Penjualan Rp50.000 jam 06:00 WIB 15 Juli →
dilaporkan 0 untuk 15 Juli, bocor Rp50.000 ke laporan 14 Juli.

**Fix (pilih satu, konsisten):**
- [x] Opsi A (disarankan): ubah semua default schema jadi waktu lokal:
      `strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')`
- [ ] Opsi B: simpan UTC, konversi rentang filter laporan ke UTC sebelum query.

Yang penting: satu basis waktu konsisten antara penyimpanan dan query.

**Diterapkan:** Opsi A. Ke-7 kolom `created_at`/`applied_at` di
`src/database/schema.py` (baris 27, 37, 48, 61, 70, 80, 87) kini pakai
`'now', 'localtime'`. Timestamp yang tersimpan sekarang sejajar dengan rentang
tanggal lokal yang dipakai laporan & input user. Belum ada file DB (`data/`
kosong), jadi tidak perlu migrasi — schema dibuat fresh dengan default benar.
Catatan: karena `CREATE TABLE IF NOT EXISTS` idempotent, jika kelak ada DB lama,
default baru tidak otomatis berlaku pada tabel yang sudah ada.

---

## [x] 2. COGS = 0 untuk BBM yang dinonaktifkan (laba dilaporkan lebih besar) - SELESAI

**Dampak:** Jika sebuah BBM punya transaksi lalu di-set `is_active = 0`,
modal terpakai (COGS) untuk transaksi itu jadi 0 → laba dilaporkan lebih
besar dari kenyataan.

**Akar masalah:** `src/services/report.py:293-302`
- `_get_fuel_type_info()` hanya ambil `WHERE is_active = 1`.
- `_build_per_fuel` tetap iterasi semua transaksi periode; untuk fuel nonaktif
  `fuel_info.get(ft_id, {})` → `{}` → `modal_per_liter = 0`.

**Fix:**
- [x] Ambil modal dari SEMUA `fuel_types` (buang filter `is_active = 1`) untuk
      keperluan perhitungan modal historis. — `src/services/report.py`:
      `_get_fuel_type_info()` kini query tanpa filter `is_active`.

---

## [x] 3. Stok bisa jadi negatif lewat adjustment (invariant tidak ditegakkan) — SELESAI

**Dampak:** Adjustment negatif besar bisa membuat stok minus tanpa error.

**Akar masalah:** `src/services/adjustment.py` — `create_stock_adjustment`
tidak pernah memvalidasi stok hasil ≥ 0. `NegativeStockResultError` diimpor
di `src/services/transaction.py:25` tapi tidak pernah di-raise di mana pun.

**Fix:**
- [ ] Hitung `stock_after` sebelum commit; jika < 0, raise
      `NegativeStockResultError` dan batalkan adjustment.

---

## [x] 4. Race pada pengambilan record adjustment — SELESAI

**Dampak:** Rendah untuk CLI single-user, tapi salah secara prinsip — bisa
ambil baris milik proses lain.

**Akar masalah:** `src/services/adjustment.py:124`
`WHERE id = (SELECT MAX(id) FROM stock_adjustments)`.

**Fix:**
- [x] Gunakan `cursor.lastrowid` dari INSERT (pola yang sudah dipakai
      `transaction.py`, `restock.py`, `expense.py`). Fetch record via
      `WHERE id = ?` di dalam blok `with` yang sama; blok `connection_context()`
      kedua yang menjalankan `MAX(id)` dihapus.

---

## [x] 5. Drift pembulatan liter antara validasi dan penyimpanan — SELESAI

**Dampak:** Selisih kecil terakumulasi seiring banyak transaksi; stok tersimpan
sedikit berbeda dari yang divalidasi.

**Akar masalah:** `src/services/transaction.py:140-167` — validasi stok pakai
`liters_raw`, tapi INSERT pakai `round(liters_raw, 2)`. Perhitungan stok
berikutnya menjumlahkan nilai yang sudah dibulatkan.

**Fix:**
- [ ] Konsistenkan: validasi dan simpan nilai liter yang sama (keduanya raw
      atau keduanya rounded), atau dokumentasikan toleransi secara eksplisit.

---

## Catatan verifikasi
- Bug #1, #2, #5: dikonfirmasi lewat eksekusi langsung.
- Bug #3, #4: dikonfirmasi lewat pembacaan kode (impor tak terpakai + query MAX).
