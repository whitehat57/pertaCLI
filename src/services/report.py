"""Modul Laporan — agregasi data untuk laporan harian, bulanan, dan status stok.

MODUL INI MURNI READ-ONLY. Tidak ada INSERT/UPDATE/DELETE di sini.

Semua fungsi laporan menggunakan snapshot data yang sudah tersimpan:
- Omzet & liter dari transactions.nominal dan transactions.liters (snapshot)
- Harga modal dari fuel_types (KONSTAN, bukan snapshot — karena modal tidak berubah)
- Stok dari get_all_stock_levels() (Hari 2) — tidak ada duplikasi logika
"""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import List, Optional

from src.database.connection import connection_context
from src.services.stock import get_all_stock_levels, get_sell_price
from src.services.transaction import TransactionRecord

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes — struktur return yang jelas untuk tiap laporan
# ---------------------------------------------------------------------------


@dataclass
class PerFuelType:
    """Agregasi per jenis BBM dalam satu periode.

    Attributes:
        fuel_name: Nama BBM.
        omzet: Total nominal penjualan (Rupiah).
        liters: Total liter terjual.
        modal_per_liter: Harga modal per liter (konstan dari fuel_types).
        modal_terpakai: Biaya modal untuk liter yang terjual (COGS).
    """
    fuel_name: str
    omzet: int
    liters: float
    modal_per_liter: float
    modal_terpakai: float


@dataclass
class ExpenseBreakdown:
    """Breakdown biaya operasional per kategori.

    Attributes:
        category_name: Nama kategori expense.
        total: Total nominal untuk kategori tersebut.
        count: Jumlah transaksi expense.
    """
    category_name: str
    total: int
    count: int


@dataclass
class DailyReport:
    """Laporan harian — agregasi satu hari kalender.

    Attributes:
        tanggal: Tanggal laporan.
        per_fuel: Daftar agregasi per jenis BBM.
        total_omzet: Omzet semua jenis BBM.
        total_liters: Total liter terjual semua jenis BBM.
        total_modal_terpakai: Total COGS semua jenis BBM.
        laba_kotor: Omzet - Modal Terpakai.
        expenses: Breakdown biaya operasional per kategori.
        total_expenses: Total biaya operasional.
        laba_bersih: Laba Kotor - Total Expenses.
        jumlah_transaksi: Total jumlah transaksi jual.
    """
    tanggal: date
    per_fuel: List[PerFuelType]
    total_omzet: int
    total_liters: float
    total_modal_terpakai: float
    laba_kotor: float
    expenses: List[ExpenseBreakdown]
    total_expenses: int
    laba_bersih: float
    jumlah_transaksi: int


@dataclass
class MonthlyReport:
    """Laporan bulanan — agregasi satu bulan kalender.

    Attributes:
        tahun: Tahun laporan.
        bulan: Bulan laporan (1-12).
        per_fuel: Daftar agregasi per jenis BBM.
        total_omzet: Omzet semua jenis BBM.
        total_liters: Total liter terjual.
        total_modal_terpakai: Total COGS.
        laba_kotor: Omzet - Modal Terpakai.
        expenses: Breakdown biaya operasional per kategori.
        total_expenses: Total biaya operasional.
        laba_bersih: Laba Kotor - Total Expenses.
        jumlah_transaksi: Total jumlah transaksi jual.
        rata_rata_omzet_harian: Omzet / jumlah hari dalam bulan.
        total_restok_liters: Total liter direstok dalam bulan ini.
        total_restok_biaya: Total biaya restok dalam bulan ini.
    """
    tahun: int
    bulan: int
    per_fuel: List[PerFuelType]
    total_omzet: int
    total_liters: float
    total_modal_terpakai: float
    laba_kotor: float
    expenses: List[ExpenseBreakdown]
    total_expenses: int
    laba_bersih: float
    jumlah_transaksi: int
    rata_rata_omzet_harian: float
    total_restok_liters: float
    total_restok_biaya: int


@dataclass
class StockStatus:
    """Status stok satu jenis BBM.

    Attributes:
        fuel_name: Nama BBM.
        current_liters: Stok liter saat ini.
        sell_price: Harga jual aktif per liter.
        estimasi_nilai_jual: Stok x harga jual (Rupiah).
        modal_per_liter: Harga modal per liter.
        estimasi_nilai_modal: Stok x harga modal (Rupiah).
    """
    fuel_name: str
    current_liters: float
    sell_price: float
    estimasi_nilai_jual: int
    modal_per_liter: float
    estimasi_nilai_modal: float


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _get_date_range(tanggal: date) -> tuple[str, str]:
    """Mengembalikan string start/end datetime untuk satu hari kalender.

    Args:
        tanggal: Tanggal yang akan dicari rentangnya.

    Returns:
        Tuple (start_datetime, end_datetime) dalam format SQLite.
    """
    start = f'{tanggal.isoformat()} 00:00:00'
    end = f'{tanggal.isoformat()} 23:59:59'
    return start, end


def _get_month_range(tahun: int, bulan: int) -> tuple[str, str]:
    """Mengembalikan string start/end datetime untuk satu bulan kalender.

    Args:
        tahun: Tahun (misal 2026).
        bulan: Bulan (1-12).

    Returns:
        Tuple (start_datetime, end_datetime) dalam format SQLite.
    """
    # Hari pertama bulan ini
    start_date = date(tahun, bulan, 1)
    # Hari terakhir bulan ini = hari pertama bulan depan - 1 hari
    if bulan == 12:
        end_date = date(tahun + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = date(tahun, bulan + 1, 1) - timedelta(days=1)

    start = f'{start_date.isoformat()} 00:00:00'
    end = f'{end_date.isoformat()} 23:59:59'
    return start, end


def _get_fuel_type_info() -> list[dict]:
    """Mengambil info SEMUA fuel_types, termasuk yang nonaktif (is_active = 0).

    TANPA filter is_active karena info ini dipakai untuk perhitungan modal
    historis (COGS) — transaksi BBM yang sudah dinonaktifkan tetap harus
    punya modal agar laporan laba akurat. Fix bug #2 (COGS = 0 untuk BBM
    nonaktif).

    Returns:
        List of dict dengan keys: id, name, modal_price, jerigen_size, sell_price.
    """
    with connection_context() as conn:
        rows = conn.execute(
            'SELECT id, name, modal_price, jerigen_size, sell_price '
            'FROM fuel_types ORDER BY id'
        ).fetchall()
    return [dict(r) for r in rows]


def _get_transaction_aggregates(
    start_dt: str, end_dt: str,
) -> list[dict]:
    """Mengambil agregasi transaksi per jenis BBM dalam rentang waktu.

    Args:
        start_dt: Start datetime string.
        end_dt: End datetime string.

    Returns:
        List of dict: fuel_type_id, fuel_name, total_omzet, total_liters, count.
    """
    query = """
        SELECT
            t.fuel_type_id,
            ft.name AS fuel_name,
            COALESCE(SUM(t.nominal), 0) AS total_omzet,
            COALESCE(SUM(t.liters), 0) AS total_liters,
            COUNT(*) AS count
        FROM transactions t
        JOIN fuel_types ft ON ft.id = t.fuel_type_id
        WHERE t.created_at >= ? AND t.created_at <= ?
        GROUP BY t.fuel_type_id
        ORDER BY t.fuel_type_id
    """
    with connection_context() as conn:
        rows = conn.execute(query, (start_dt, end_dt)).fetchall()
    return [dict(r) for r in rows]


def _get_expense_aggregates(start_dt: str, end_dt: str) -> list[dict]:
    """Mengambil agregasi expense per kategori dalam rentang waktu.

    Args:
        start_dt: Start datetime string.
        end_dt: End datetime string.

    Returns:
        List of dict: category_id, category_name, total, count.
    """
    query = """
        SELECT
            e.category_id,
            ec.name AS category_name,
            COALESCE(SUM(e.amount), 0) AS total,
            COUNT(*) AS count
        FROM expenses e
        JOIN expense_categories ec ON ec.id = e.category_id
        WHERE e.created_at >= ? AND e.created_at <= ?
        GROUP BY e.category_id
        ORDER BY e.category_id
    """
    with connection_context() as conn:
        rows = conn.execute(query, (start_dt, end_dt)).fetchall()
    return [dict(r) for r in rows]


def _get_restock_aggregates(start_dt: str, end_dt: str) -> dict:
    """Mengambil total restok dalam rentang waktu.

    Args:
        start_dt: Start datetime string.
        end_dt: End datetime string.

    Returns:
        Dict: total_liters, total_biaya.
    """
    query = """
        SELECT
            COALESCE(SUM(r.jerigen_qty * ft.jerigen_size), 0) AS total_liters,
            COALESCE(SUM(r.total_cost), 0) AS total_biaya
        FROM restocks r
        JOIN fuel_types ft ON ft.id = r.fuel_type_id
        WHERE r.created_at >= ? AND r.created_at <= ?
    """
    with connection_context() as conn:
        row = conn.execute(query, (start_dt, end_dt)).fetchone()
    return {'total_liters': float(row['total_liters']),
            'total_biaya': int(row['total_biaya'])}


def _build_per_fuel(agg_rows: list[dict]) -> tuple[list[PerFuelType], int, float, float]:
    """Membangun list PerFuelType dari hasil agregasi transaksi.

    Menghitung modal per liter dari fuel_types (KONSTAN),
    lalu modal_terpakai = liters * modal_per_liter.

    Args:
        agg_rows: Hasil dari _get_transaction_aggregates.

    Returns:
        Tuple (list PerFuelType, total_omzet, total_liters, total_modal_terpakai).
    """
    fuel_info = {f['id']: f for f in _get_fuel_type_info()}
    per_fuel: list[PerFuelType] = []
    total_omzet = 0
    total_liters = 0.0
    total_modal = 0.0

    for row in agg_rows:
        ft_id = row['fuel_type_id']
        info = fuel_info.get(ft_id, {})
        modal_per_liter = info.get('modal_price', 0) / info.get('jerigen_size', 1)
        liters = float(row['total_liters'])
        modal_terpakai = liters * modal_per_liter

        per_fuel.append(PerFuelType(
            fuel_name=row['fuel_name'],
            omzet=int(row['total_omzet']),
            liters=liters,
            modal_per_liter=round(modal_per_liter, 2),
            modal_terpakai=round(modal_terpakai, 2),
        ))
        total_omzet += int(row['total_omzet'])
        total_liters += liters
        total_modal += modal_terpakai

    return per_fuel, total_omzet, round(total_liters, 2), round(total_modal, 2)


def _build_expenses(exp_rows: list[dict]) -> tuple[list[ExpenseBreakdown], int]:
    """Membangun list ExpenseBreakdown dari hasil agregasi expense.

    Args:
        exp_rows: Hasil dari _get_expense_aggregates.

    Returns:
        Tuple (list ExpenseBreakdown, total_expenses).
    """
    expenses: list[ExpenseBreakdown] = []
    total_expenses = 0
    for row in exp_rows:
        expenses.append(ExpenseBreakdown(
            category_name=row['category_name'],
            total=int(row['total']),
            count=int(row['count']),
        ))
        total_expenses += int(row['total'])
    return expenses, total_expenses


# ---------------------------------------------------------------------------
# Public API — Laporan Harian
# ---------------------------------------------------------------------------


def get_daily_report(tanggal: date) -> DailyReport:
    """Membuat laporan harian untuk tanggal tertentu.

    Args:
        tanggal: Tanggal laporan (datetime.date).

    Returns:
        DailyReport — laporan lengkap dengan omzet, laba, expenses.

    Raises:
        sqlite3.Error: Jika gagal query database.
    """
    start_dt, end_dt = _get_date_range(tanggal)

    # Agregasi transaksi
    tx_rows = _get_transaction_aggregates(start_dt, end_dt)
    per_fuel, total_omzet, total_liters, total_modal = _build_per_fuel(tx_rows)

    # Jumlah transaksi
    jumlah_transaksi = sum(int(r['count']) for r in tx_rows)

    # Agregasi expense
    exp_rows = _get_expense_aggregates(start_dt, end_dt)
    expenses, total_expenses = _build_expenses(exp_rows)

    laba_kotor = round(total_omzet - total_modal, 2)
    laba_bersih = round(laba_kotor - total_expenses, 2)

    return DailyReport(
        tanggal=tanggal,
        per_fuel=per_fuel,
        total_omzet=total_omzet,
        total_liters=total_liters,
        total_modal_terpakai=total_modal,
        laba_kotor=laba_kotor,
        expenses=expenses,
        total_expenses=total_expenses,
        laba_bersih=laba_bersih,
        jumlah_transaksi=jumlah_transaksi,
    )


# ---------------------------------------------------------------------------
# Public API — Laporan Bulanan
# ---------------------------------------------------------------------------


def get_monthly_report(tahun: int, bulan: int) -> MonthlyReport:
    """Membuat laporan bulanan untuk tahun dan bulan tertentu.

    Args:
        tahun: Tahun (misal 2026).
        bulan: Bulan (1-12).

    Returns:
        MonthlyReport — laporan lengkap dengan omzet, laba, expenses, restok.

    Raises:
        ValueError: Jika bulan tidak dalam range 1-12.
        sqlite3.Error: Jika gagal query database.
    """
    if not 1 <= bulan <= 12:
        raise ValueError(f'Bulan harus 1-12, tetapi diberikan {bulan}.')

    start_dt, end_dt = _get_month_range(tahun, bulan)

    # Agregasi transaksi
    tx_rows = _get_transaction_aggregates(start_dt, end_dt)
    per_fuel, total_omzet, total_liters, total_modal = _build_per_fuel(tx_rows)

    jumlah_transaksi = sum(int(r['count']) for r in tx_rows)

    # Agregasi expense
    exp_rows = _get_expense_aggregates(start_dt, end_dt)
    expenses, total_expenses = _build_expenses(exp_rows)

    # Agregasi restok
    restok = _get_restock_aggregates(start_dt, end_dt)

    laba_kotor = round(total_omzet - total_modal, 2)
    laba_bersih = round(laba_kotor - total_expenses, 2)

    # Rata-rata omzet harian
    if bulan == 12:
        hari_dalam_bulan = (date(tahun + 1, 1, 1) - date(tahun, bulan, 1)).days
    else:
        hari_dalam_bulan = (date(tahun, bulan + 1, 1) - date(tahun, bulan, 1)).days
    rata_omzet = round(total_omzet / hari_dalam_bulan, 2) if hari_dalam_bulan > 0 else 0.0

    return MonthlyReport(
        tahun=tahun,
        bulan=bulan,
        per_fuel=per_fuel,
        total_omzet=total_omzet,
        total_liters=total_liters,
        total_modal_terpakai=total_modal,
        laba_kotor=laba_kotor,
        expenses=expenses,
        total_expenses=total_expenses,
        laba_bersih=laba_bersih,
        jumlah_transaksi=jumlah_transaksi,
        rata_rata_omzet_harian=rata_omzet,
        total_restok_liters=restok['total_liters'],
        total_restok_biaya=restok['total_biaya'],
    )


# ---------------------------------------------------------------------------
# Public API — Riwayat Transaksi dengan Filter Tanggal
# ---------------------------------------------------------------------------


def get_transaction_history(
    fuel_type_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 1000,
    offset: int = 0,
    order_desc: bool = True,
) -> List[TransactionRecord]:
    """Mengambil riwayat transaksi dengan filter opsional.

    Fungsi ini adalah versi lengkap dari get_transaction_history di
    modul transaction.py, dengan tambahan filter rentang tanggal.

    Args:
        fuel_type_id: Filter jenis BBM (None = semua).
        start_date: Filter tanggal awal (None = tanpa batas awal).
        end_date: Filter tanggal akhir (None = tanpa batas akhir).
        limit: Maksimal record (default 1000).
        offset: Lompatan record (default 0).
        order_desc: True = terbaru dulu, False = terlama dulu.

    Returns:
        List[TransactionRecord] — riwayat transaksi.

    Raises:
        ValueError: Jika limit/offset tidak valid.
        sqlite3.Error: Jika gagal query database.
    """
    if limit <= 0:
        raise ValueError(f'limit harus > 0, tetapi diberikan {limit}.')
    if offset < 0:
        raise ValueError(f'offset harus >= 0, tetapi diberikan {offset}.')

    conditions: List[str] = []
    params: List = []

    if fuel_type_id is not None:
        with connection_context() as conn:
            fuel_row = conn.execute(
                'SELECT id FROM fuel_types WHERE id = ?',
                (fuel_type_id,),
            ).fetchone()
        if fuel_row is None:
            from src.exceptions import InvalidFuelTypeError
            raise InvalidFuelTypeError(fuel_type_id)
        conditions.append('t.fuel_type_id = ?')
        params.append(fuel_type_id)

    if start_date is not None:
        conditions.append('t.created_at >= ?')
        params.append(f'{start_date.isoformat()} 00:00:00')

    if end_date is not None:
        conditions.append('t.created_at <= ?')
        params.append(f'{end_date.isoformat()} 23:59:59')

    where_clause = ''
    if conditions:
        where_clause = 'WHERE ' + ' AND '.join(conditions)

    order = 'DESC' if order_desc else 'ASC'

    query = f"""
        SELECT
            t.id,
            t.fuel_type_id,
            ft.name AS fuel_name,
            t.nominal,
            t.price_per_liter,
            t.liters,
            t.created_at
        FROM transactions t
        JOIN fuel_types ft ON ft.id = t.fuel_type_id
        {where_clause}
        ORDER BY t.created_at {order}
        LIMIT ? OFFSET ?
    """

    params.extend([limit, offset])

    with connection_context() as conn:
        rows = conn.execute(query, params).fetchall()

    return [
        TransactionRecord(
            id=row['id'],
            fuel_type_id=row['fuel_type_id'],
            fuel_name=row['fuel_name'],
            nominal=row['nominal'],
            price_per_liter=row['price_per_liter'],
            liters=row['liters'],
            remaining_stock=0.0,
            created_at=row['created_at'],
        )
        for row in rows
    ]


# ---------------------------------------------------------------------------
# Public API — Status Stok Real-time
# ---------------------------------------------------------------------------


def get_stock_status() -> List[StockStatus]:
    """Membuat laporan status stok real-time untuk semua jenis BBM.

    Menggunakan get_all_stock_levels() dari modul stock (Hari 2) —
    TIDAK ada duplikasi logika agregasi stok.

    Returns:
        List[StockStatus] — status stok per jenis BBM dengan estimasi nilai.

    Raises:
        sqlite3.Error: Jika gagal query database.
    """
    stock_levels = get_all_stock_levels()
    fuel_info = {f['id']: f for f in _get_fuel_type_info()}

    result: List[StockStatus] = []
    for sl in stock_levels:
        info = fuel_info.get(sl.fuel_type_id, {})
        sell_price = float(info.get('sell_price', 0))
        modal_per_liter = info.get('modal_price', 0) / max(info.get('jerigen_size', 1), 1)

        result.append(StockStatus(
            fuel_name=sl.fuel_name,
            current_liters=sl.current_liters,
            sell_price=sell_price,
            estimasi_nilai_jual=int(sl.current_liters * sell_price),
            modal_per_liter=round(modal_per_liter, 2),
            estimasi_nilai_modal=round(sl.current_liters * modal_per_liter, 2),
        ))

    return result