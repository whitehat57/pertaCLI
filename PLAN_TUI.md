# Rencana: TUI Textual untuk pertaCLI (target Termux/Android)

## Tujuan
Membangun antarmuka TUI berbasis **Textual** yang enak dipakai di Termux (layar
sempit, sentuh + keyboard), sebagai presentation layer baru di samping `main.py`.
**Tidak ada logika bisnis baru** — TUI hanya memanggil service yang sudah ada.

## Prinsip
- Service layer TIDAK disentuh. Semua bug fix (#1–#5) tetap utuh.
- `main.py` (menu teks lama) dibiarkan sebagai fallback.
- Entry point baru: `tui.py` (jalankan `python tui.py` atau `python -m src.tui`).
- Desain mobile-first: lebar minimum ~40 kolom, navigasi bisa full-keyboard
  DAN tap (Textual mendukung mouse/touch di Termux).

## Dependensi
- Tambah `textual>=0.60` ke `requirements.txt`.
- Termux: `pkg install python`, lalu `pip install textual`. Tidak perlu Rust.

## Struktur file baru
```
tui.py                      # launcher tipis: PertaminiApp().run()
src/tui/__init__.py
src/tui/app.py              # PertaminiApp: layout, bindings global, navigasi
src/tui/theme.tcss          # styling (warna, layout responsif)
src/tui/screens/
    dashboard.py            # ringkasan stok + shortcut (layar utama)
    transaksi.py            # form transaksi jual
    stok.py                 # tabel status stok real-time
    restok.py               # form restok
    adjustment.py           # form koreksi stok
    expense.py              # form biaya operasional
    laporan.py              # laporan harian & bulanan (tab)
    riwayat.py              # DataTable riwayat transaksi
    harga.py                # update harga jual
    backup.py               # backup + list backup
src/tui/widgets/
    fuel_select.py          # widget pilih BBM (Solar/Pertalite) dipakai ulang
    result_panel.py         # panel hasil sukses/error konsisten
```

## Pemetaan fungsi (11 menu → service, sudah diverifikasi)
| Layar       | Service call |
|-------------|--------------|
| Transaksi   | `create_transaction(fuel_type_id, nominal)` |
| Stok        | `get_stock_status()` |
| Restok      | `create_restock(fuel_type_id, jerigen_qty)` |
| Adjustment  | `get_current_stock()`, `create_stock_adjustment(id, correction, reason)` |
| Expense     | `get_expense_categories()`, `create_expense(cat_id, amount, desc)` |
| Laporan     | `get_daily_report(date)`, `get_monthly_report(tahun, bulan)` |
| Riwayat     | `get_transaction_history(...)` (versi report.py) |
| Harga       | `update_fuel_price(fuel_type_id, new_price)` |
| Backup      | `backup_database()`, `list_backups()` |

## Penanganan error
Bungkus tiap service call; tangkap `PertaminiError` + subclass (termasuk
`NegativeStockResultError` & `InsufficientStockError` dari fix kita) dan
tampilkan di `result_panel` dengan warna merah — bukan crash. `ValueError`
(harga/expense) juga ditangkap.

## Interaksi (mobile-friendly)
- Navigasi utama: daftar menu di dashboard, panah/tab + Enter, atau tap.
- `Escape` / tombol "Kembali" di tiap layar → dashboard.
- `q` keluar (dengan konfirmasi).
- Footer menampilkan keybinding aktif (Textual `Footer`).
- Input angka pakai `Input(type="number")` + validasi sebelum submit,
  mereplikasi aturan `min_val` dari helper `_input_int/_input_float` lama.

## Startup
`tui.py` memanggil `create_tables()` + `seed_all()` (idempotent, sama seperti
`main.py`) sebelum `app.run()`, supaya DB siap saat pertama dijalankan.

## Verifikasi
- `python -c "import tui"` untuk cek import bersih.
- Textual punya mode headless/snapshot untuk test; minimal jalankan
  `textual run --dev tui.py` di desktop untuk sanity check sebelum ke Termux.
- Test manual di Termux diserahkan ke kamu (sesuai permintaan sebelumnya).

## Yang TIDAK dilakukan
- Tidak mengubah service, schema, atau bug fix.
- Tidak menghapus `main.py`.
- Tidak menambah fitur bisnis baru (mis. edit transaksi) — di luar scope.
