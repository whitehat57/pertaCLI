"""Pertamini CLI — Aplikasi Manajemen Pertamini.

Menu interaktif utama yang menyatukan semua modul dari Hari 1-6.
Ini adalah presentation layer tipis — tidak ada logika bisnis baru di sini.
"""

import logging
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from src.database.schema import create_tables
from src.database.seed import seed_all
from src.services.restock import create_restock as service_create_restock
from src.services.transaction import create_transaction as service_create_transaction
from src.services.stock import get_current_stock
from src.services.adjustment import create_stock_adjustment
from src.services.expense import create_expense, get_expense_categories
from src.services.price import update_fuel_price
from src.services.report import (
    get_daily_report,
    get_monthly_report,
    get_transaction_history as get_report_tx,
    get_stock_status,
)
from src.services.backup import backup_database, list_backups
from src.exceptions import (
    InsufficientStockError,
    InvalidTransactionAmountError,
    InvalidFuelTypeError,
    InvalidPriceError,
    InvalidCategoryError,
    MissingAdjustmentReasonError,
    ZeroAdjustmentError,
    NegativeStockResultError,
    PertaminiError,
)

# ---------------------------------------------------------------------------
# Logging — minimal ke stderr, biar stdout bersih untuk CLI
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.WARNING,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    stream=sys.stderr,
)

# Matikan logging dari modul database/koneksi yang spam di CLI
logging.getLogger('src.database.connection').setLevel(logging.WARNING)
logging.getLogger('src.database.schema').setLevel(logging.WARNING)
logging.getLogger('src.database.seed').setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helper input
# ---------------------------------------------------------------------------


def _input_int(prompt: str, min_val: Optional[int] = None) -> int:
    """Meminta input angka integer dari user dengan validasi.

    Args:
        prompt: Teks yang ditampilkan ke user.
        min_val: Nilai minimum (None = tanpa batas).

    Returns:
        Integer yang diinput user.

    Raises:
        KeyboardInterrupt: Jika user menekan Ctrl+C.
    """
    while True:
        try:
            raw = input(prompt).strip()
            if raw == '':
                print(' Input tidak boleh kosong. Silakan coba lagi.')
                continue
            value = int(raw)
            if min_val is not None and value < min_val:
                print(f' Nilai harus >= {min_val}, tetapi diberikan {value}.')
                continue
            return value
        except ValueError:
            print(' Input harus berupa angka. Silakan coba lagi.')
        except KeyboardInterrupt:
            print()
            raise


def _input_float(prompt: str, min_val: Optional[float] = None) -> float:
    """Meminta input angka desimal dari user dengan validasi.

    Args:
        prompt: Teks yang ditampilkan ke user.
        min_val: Nilai minimum (None = tanpa batas).

    Returns:
        Float yang diinput user.
    """
    while True:
        try:
            raw = input(prompt).strip()
            if raw == '':
                print(' Input tidak boleh kosong. Silakan coba lagi.')
                continue
            value = float(raw)
            if min_val is not None and value < min_val:
                print(f' Nilai harus >= {min_val}, tetapi diberikan {value}.')
                continue
            return value
        except ValueError:
            print(' Input harus berupa angka. Silakan coba lagi.')
        except KeyboardInterrupt:
            print()
            raise


def _input_string(prompt: str, allow_empty: bool = False) -> str:
    """Meminta input string dari user.

    Args:
        prompt: Teks yang ditampilkan.
        allow_empty: Apakah string kosong diperbolehkan.

    Returns:
        String yang diinput user (sudah di-strip).
    """
    while True:
        try:
            raw = input(prompt).strip()
            if not allow_empty and raw == '':
                print(' Input tidak boleh kosong.')
                continue
            return raw
        except KeyboardInterrupt:
            print()
            raise


def _input_pilihan_bbm() -> int:
    """Menampilkan pilihan jenis BBM dan mengembalikan ID yang dipilih.

    Returns:
        int: fuel_type_id (1=Solar, 2=Pertalite).
    """
    print()
    print('  Jenis BBM:')
    print('    1. Solar')
    print('    2. Pertalite')
    return _input_int('  Pilih [1-2]: ', min_val=1)


def _press_enter() -> None:
    """Menunggu user menekan Enter untuk melanjutkan."""
    try:
        input('\n  Tekan Enter untuk kembali ke menu...')
    except KeyboardInterrupt:
        print()
        raise


# ---------------------------------------------------------------------------
# Handler untuk setiap opsi menu
# ---------------------------------------------------------------------------


def _handle_transaksi_jual() -> None:
    """Menu 1: Transaksi Jual."""
    print('\n' + '=' * 60)
    print('  TRANSAKSI JUAL')
    print('=' * 60)

    try:
        fuel_type_id = _input_pilihan_bbm()
        nominal = _input_int('  Nominal Rupiah (contoh: 10000): ', min_val=1)

        result = service_create_transaction(fuel_type_id, nominal)

        print(f'\n  Transaksi berhasil!')
        print(f'  BBM        : {result.fuel_name}')
        print(f'  Nominal    : Rp{result.nominal:,}')
        print(f'  Liter      : {result.liters} L')
        print(f'  Harga/L    : Rp{result.price_per_liter:,.0f}')
        print(f'  Sisa stok  : {result.remaining_stock:.2f} L')

    except InvalidTransactionAmountError as e:
        print(f'\n  [ERROR] {e}')
    except InsufficientStockError as e:
        print(f'\n  [ERROR] {e}')
    except InvalidFuelTypeError as e:
        print(f'\n  [ERROR] {e}')
    except PertaminiError as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_lihat_stok() -> None:
    """Menu 2: Lihat Status Stok."""
    print('\n' + '=' * 60)
    print('  STATUS STOK REAL-TIME')
    print('=' * 60)

    try:
        status_list = get_stock_status()

        if not status_list:
            print('\n  Tidak ada data stok.')
        else:
            print()
            print(f'  {"BBM":<15} {"Stok (L)":<12} {"Harga Jual":<15} '
                  f'{"Nilai Jual":<15} {"Nilai Modal":<15}')
            print(f'  {"-"*15} {"-"*12} {"-"*15} {"-"*15} {"-"*15}')
            for s in status_list:
                print(f'  {s.fuel_name:<15} {s.current_liters:<12.2f} '
                      f'Rp{s.sell_price:<10,.0f}/L '
                      f'Rp{s.estimasi_nilai_jual:<10,} '
                      f'Rp{s.estimasi_nilai_modal:<10,.0f}')

    except Exception as e:
        print(f'\n  [ERROR] Gagal mengambil data stok: {e}')

    _press_enter()


def _handle_restok() -> None:
    """Menu 3: Restok BBM."""
    print('\n' + '=' * 60)
    print('  RESTOK BBM')
    print('=' * 60)

    try:
        fuel_type_id = _input_pilihan_bbm()
        jerigen_qty = _input_int('  Jumlah jerigen: ', min_val=1)

        result = service_create_restock(fuel_type_id, jerigen_qty)

        print(f'\n  Restok berhasil!')
        print(f'  BBM         : {result.fuel_name}')
        print(f'  Jerigen     : {result.jerigen_qty} x 35L')
        print(f'  Total liter : {result.total_liters} L')
        print(f'  Total biaya : Rp{result.total_cost:,}')

    except InvalidFuelTypeError as e:
        print(f'\n  [ERROR] {e}')
    except ValueError as e:
        print(f'\n  [ERROR] {e}')
    except PertaminiError as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_adjustment() -> None:
    """Menu 4: Koreksi Stok (Adjustment)."""
    print('\n' + '=' * 60)
    print('  KOREKSI STOK (ADJUSTMENT)')
    print('=' * 60)
    print('  Gunakan positif untuk menambah stok,')
    print('  negatif untuk mengurangi stok.')
    print('  Contoh: +5.0 (tambah 5L), -3.0 (kurangi 3L)')

    try:
        fuel_type_id = _input_pilihan_bbm()

        # Tampilkan stok saat ini
        current = get_current_stock(fuel_type_id)
        fuel_name = 'Solar' if fuel_type_id == 1 else 'Pertalite'
        print(f'\n  Stok {fuel_name} saat ini: {current:.2f} L')

        correction = _input_float('  Koreksi liter (bisa negatif): ')
        reason = _input_string('  Alasan koreksi (WAJIB): ')

        result = create_stock_adjustment(fuel_type_id, correction, reason)

        print(f'\n  Adjustment berhasil!')
        print(f'  BBM          : {result.fuel_name}')
        print(f'  Koreksi      : {result.liter_correction:+.1f} L')
        print(f'  Stok sebelum : {result.stock_before:.2f} L')
        print(f'  Stok setelah : {result.stock_after:.2f} L')
        print(f'  Alasan       : {result.reason}')

    except InvalidFuelTypeError as e:
        print(f'\n  [ERROR] {e}')
    except MissingAdjustmentReasonError as e:
        print(f'\n  [ERROR] {e}')
    except ZeroAdjustmentError as e:
        print(f'\n  [ERROR] {e}')
    except NegativeStockResultError as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_expense() -> None:
    """Menu 5: Catat Biaya Operasional."""
    print('\n' + '=' * 60)
    print('  CATAT BIAYA OPERASIONAL')
    print('=' * 60)

    try:
        # Tampilkan kategori
        categories = get_expense_categories()
        print()
        print('  Kategori:')
        for cat in categories:
            print(f'    {cat.id}. {cat.name} — {cat.description}')

        category_id = _input_int('  Pilih kategori [1-5]: ', min_val=1)
        # Validasi kategori ada
        if not any(c.id == category_id for c in categories):
            raise InvalidCategoryError(category_id)

        amount = _input_int('  Nominal (Rupiah): ', min_val=1)
        desc = _input_string('  Deskripsi (opsional, kosongkan jika tidak ada): ',
                             allow_empty=True)

        result = create_expense(category_id, amount, desc)

        print(f'\n  Biaya tercatat!')
        print(f'  Kategori : {result.category_name}')
        print(f'  Nominal  : Rp{result.amount:,}')
        print(f'  Keterangan: {result.description or "(tidak ada)"}')

    except InvalidCategoryError as e:
        print(f'\n  [ERROR] {e}')
    except ValueError as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_laporan_harian() -> None:
    """Menu 6: Laporan Harian."""
    print('\n' + '=' * 60)
    print('  LAPORAN HARIAN')
    print('=' * 60)

    try:
        tahun = _input_int('  Tahun (contoh: 2026): ', min_val=2020)
        bulan = _input_int('  Bulan (1-12): ', min_val=1)
        if bulan > 12:
            print('  Bulan harus 1-12.')
            _press_enter()
            return
        tanggal = _input_int('  Tanggal (1-31): ', min_val=1)
        try:
            tgl = date(tahun, bulan, tanggal)
        except ValueError:
            print(f'  Tanggal tidak valid: {tahun}-{bulan:02d}-{tanggal:02d}')
            _press_enter()
            return

        report = get_daily_report(tgl)

        print()
        print(f'  Laporan Tanggal: {tgl.isoformat()}')
        print(f'  {"="*50}')
        print(f'  Jumlah Transaksi: {report.jumlah_transaksi}')
        print()

        if report.per_fuel:
            print(f'  {"Jenis BBM":<15} {"Omzet":<15} {"Liter":<10} {"Modal":<15}')
            print(f'  {"-"*55}')
            for pf in report.per_fuel:
                print(f'  {pf.fuel_name:<15} Rp{pf.omzet:<10,} {pf.liters:<8.2f}L '
                      f'Rp{pf.modal_terpakai:<10,.0f}')
            print(f'  {"-"*55}')
            print(f'  {"TOTAL":<15} Rp{report.total_omzet:<10,} '
                  f'{report.total_liters:<8.2f}L Rp{report.total_modal_terpakai:<10,.0f}')

        print(f'\n  Laba Kotor  : Rp{report.laba_kotor:,.0f}')

        if report.expenses:
            print(f'\n  Biaya Operasional:')
            for exp in report.expenses:
                print(f'    {exp.category_name:<15}: Rp{exp.total:,} ({exp.count}x)')
        print(f'  Total Biaya : Rp{report.total_expenses:,}')

        print(f'\n  LABA BERSIH: Rp{report.laba_bersih:,.0f}')

    except Exception as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_laporan_bulanan() -> None:
    """Menu 7: Laporan Bulanan."""
    print('\n' + '=' * 60)
    print('  LAPORAN BULANAN')
    print('=' * 60)

    try:
        tahun = _input_int('  Tahun (contoh: 2026): ', min_val=2020)
        bulan = _input_int('  Bulan (1-12): ', min_val=1)
        if bulan > 12:
            print('  Bulan harus 1-12.')
            _press_enter()
            return

        report = get_monthly_report(tahun, bulan)

        print()
        print(f'  Laporan Bulan: {bulan:02d}/{tahun}')
        print(f'  {"="*50}')
        print(f'  Jumlah Transaksi: {report.jumlah_transaksi}')
        print()

        if report.per_fuel:
            print(f'  {"Jenis BBM":<15} {"Omzet":<15} {"Liter":<10} {"Modal":<15}')
            print(f'  {"-"*55}')
            for pf in report.per_fuel:
                print(f'  {pf.fuel_name:<15} Rp{pf.omzet:<10,} {pf.liters:<8.2f}L '
                      f'Rp{pf.modal_terpakai:<10,.0f}')
            print(f'  {"-"*55}')
            print(f'  {"TOTAL":<15} Rp{report.total_omzet:<10,} '
                  f'{report.total_liters:<8.2f}L Rp{report.total_modal_terpakai:<10,.0f}')

        print(f'\n  Laba Kotor     : Rp{report.laba_kotor:,.0f}')
        print(f'  Total Biaya    : Rp{report.total_expenses:,}')
        print(f'  LABA BERSIH    : Rp{report.laba_bersih:,.0f}')
        print(f'\n  Rata-rata Omzet Harian: Rp{report.rata_rata_omzet_harian:,.0f}')
        print(f'  Total Restok   : {report.total_restok_liters:.0f}L')
        print(f'  Biaya Restok   : Rp{report.total_restok_biaya:,}')

    except ValueError as e:
        print(f'\n  [ERROR] {e}')
    except Exception as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_riwayat_transaksi() -> None:
    """Menu 8: Riwayat Transaksi."""
    print('\n' + '=' * 60)
    print('  RIWAYAT TRANSAKSI')
    print('=' * 60)

    try:
        print()
        print('  Filter (opsional — kosongkan untuk semua):')
        fuel_input = input('  Jenis BBM [1=Solar, 2=Pertalite, 0=semua]: ').strip()
        fuel_id: Optional[int] = None
        if fuel_input == '1':
            fuel_id = 1
        elif fuel_input == '2':
            fuel_id = 2

        tx_list = get_report_tx(fuel_type_id=fuel_id, limit=50)

        if not tx_list:
            print('\n  Tidak ada transaksi.')
        else:
            print()
            print(f'  {"ID":<5} {"BBM":<12} {"Nominal":<15} {"Liter":<10} '
                  f'{"Harga/L":<12} {"Tanggal":<20}')
            print(f'  {"-"*74}')
            for t in tx_list:
                print(f'  {t.id:<5} {t.fuel_name:<12} Rp{t.nominal:<10,} '
                      f'{t.liters:<8.2f}L Rp{t.price_per_liter:<8,.0f} '
                      f'{t.created_at[:19]}')
            print(f'\n  Total: {len(tx_list)} transaksi')

    except Exception as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_update_harga() -> None:
    """Menu 9: Update Harga Jual."""
    print('\n' + '=' * 60)
    print('  UPDATE HARGA JUAL')
    print('=' * 60)

    try:
        fuel_type_id = _input_pilihan_bbm()
        new_price = _input_float('  Harga jual baru per liter (Rupiah): ', min_val=1)

        result = update_fuel_price(fuel_type_id, new_price)
        print(f'\n  {result}')

    except InvalidPriceError as e:
        print(f'\n  [ERROR] {e}')
    except InvalidFuelTypeError as e:
        print(f'\n  [ERROR] {e}')

    _press_enter()


def _handle_backup() -> None:
    """Menu 10: Backup Database."""
    print('\n' + '=' * 60)
    print('  BACKUP DATABASE')
    print('=' * 60)

    # Tampilkan backup yang sudah ada
    existing = list_backups()
    if existing:
        print(f'\n  Backup yang tersedia ({len(existing)} file):')
        for f in existing[:5]:  # max 5 terbaru
            print(f'    - {f}')
    else:
        print('\n  Belum ada backup sebelumnya.')

    print()
    confirm = input('  Backup database sekarang? [y/N]: ').strip().lower()
    if confirm != 'y':
        print('  Backup dibatalkan.')
        _press_enter()
        return

    result = backup_database()

    if result.success:
        print(f'\n  {result.message}')
    else:
        print(f'\n  [ERROR] {result.message}')

    _press_enter()


# ---------------------------------------------------------------------------
# Menu utama
# ---------------------------------------------------------------------------


def _tampilkan_menu() -> None:
    """Menampilkan menu utama."""
    print()
    print('=' * 60)
    print('          MANAJEMEN PERTAMINI CLI')
    print('=' * 60)
    print()
    print('   1. Transaksi Jual')
    print('   2. Lihat Status Stok')
    print('   3. Restok BBM')
    print('   4. Koreksi Stok (Adjustment)')
    print('   5. Catat Biaya Operasional')
    print('   6. Laporan Harian')
    print('   7. Laporan Bulanan')
    print('   8. Riwayat Transaksi')
    print('   9. Update Harga Jual')
    print('  10. Backup Database')
    print()
    print('   0. Keluar')
    print('=' * 60)


def _handle_exit() -> bool:
    """Menangani keluar dari aplikasi.

    Returns:
        True jika user mengkonfirmasi keluar, False jika batal.
    """
    print()
    confirm = input('  Yakin ingin keluar? [y/N]: ').strip().lower()
    return confirm == 'y'


def main() -> None:
    """Entry point utama aplikasi Pertamini CLI."""
    # Setup database otomatis
    print('Pertamini CLI — Persiapan database...', end=' ', flush=True)
    try:
        create_tables()
        seed_all()
        print('OK')
    except Exception as e:
        print(f'GAGAL: {e}')
        sys.exit(1)

    # Loop menu utama
    while True:
        try:
            _tampilkan_menu()
            pilihan = _input_int('\n  Pilih menu [0-10]: ', min_val=0)

            if pilihan > 10:
                print('  Pilihan tidak valid. Masukkan angka 0-10.')
                continue

            if pilihan == 0:
                if _handle_exit():
                    print('\n  Terima kasih telah menggunakan Pertamini CLI!')
                    break
                else:
                    continue

            # Panggil handler sesuai pilihan
            handlers = {
                1: _handle_transaksi_jual,
                2: _handle_lihat_stok,
                3: _handle_restok,
                4: _handle_adjustment,
                5: _handle_expense,
                6: _handle_laporan_harian,
                7: _handle_laporan_bulanan,
                8: _handle_riwayat_transaksi,
                9: _handle_update_harga,
                10: _handle_backup,
            }
            handler = handlers.get(pilihan)
            if handler:
                handler()

        except KeyboardInterrupt:
            print('\n\n  Keluar dari aplikasi...')
            break
        except Exception as e:
            print(f'\n  [ERROR] Terjadi kesalahan tak terduga: {e}')
            _press_enter()

    print('  Sampai jumpa!')


if __name__ == '__main__':
    main()