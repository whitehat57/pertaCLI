"""Modul Transaksi Jual — pencatatan penjualan BBM ke konsumen.

Modul PALING KRITIS di seluruh aplikasi. Setiap fungsi di sini
menyentuh data uang riil dan validasi stok.

WARNING:
    - Snapshot harga (`price_per_liter`) disimpan PERMANEN di setiap baris.
      Jangan pernah referensi ke fuel_types.sell_price untuk data lama.
    - Validasi stok + insert DILAKUKAN DALAM SATU TRANSAKSI (atomic),
      mencegah TOCTOU. Jika stok tidak cukup, transaksi DIBATALKAN total.
    - Helper `_compute_stock_liters` dipakai agar perhitungan stok terjadi
      di dalam koneksi transaksi yang sama (konsisten), bukan koneksi baru.
"""

import logging
import sqlite3
from dataclasses import dataclass
from typing import List, Optional

from src.database.connection import connection_context
from src.exceptions import (
    InsufficientStockError,
    InvalidTransactionAmountError,
    InvalidFuelTypeError,
    NegativeStockResultError,
)
from src.services.stock import _get_fuel_type_row

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class TransactionRecord:
    """Satu record riwayat transaksi jual.

    Attributes:
        id: Primary key.
        fuel_type_id: ID fuel_types.
        fuel_name: Nama BBM (denormalized).
        nominal: Nominal Rupiah yang dibayar konsumen.
        price_per_liter: Harga jual per liter SAAT transaksi (snapshot).
        liters: Liter BBM yang diterima konsumen.
        remaining_stock: Stok liter yang tersisa SETELAH transaksi ini.
        created_at: Timestamp transaksi.
    """
    id: int
    fuel_type_id: int
    fuel_name: str
    nominal: int
    price_per_liter: float
    liters: float
    remaining_stock: float
    created_at: str


# ---------------------------------------------------------------------------
# Validasi
# ---------------------------------------------------------------------------


def _validate_nominal(nominal: int) -> None:
    """Memvalidasi nominal transaksi.

    Args:
        nominal: Nominal Rupiah yang akan divalidasi.

    Raises:
        InvalidTransactionAmountError: Jika nominal bukan integer positif.
    """
    if not isinstance(nominal, int):
        raise InvalidTransactionAmountError(
            f'Nominal harus berupa bilangan bulat, tetapi diberikan '
            f'"{type(nominal).__name__}".'
        )
    if nominal <= 0:
        raise InvalidTransactionAmountError(
            f'Nominal harus > 0, tetapi diberikan {nominal}.'
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create_transaction(fuel_type_id: int, nominal: int) -> TransactionRecord:
    """Mencatat transaksi penjualan BBM.

    Alur (semua di dalam SATU transaksi atomik untuk mencegah TOCTOU):
    1. Validasi nominal
    2. Ambil data fuel_type & harga jual aktif (snapshot)
    3. Hitung liter terkonversi
    4. Kunci fuel_type + hitung stok saat ini (transaksional)
    5. Validasi stok mencukupi (pakai raw liters + safet)
    6. Insert transaksi dengan snapshot harga
    7. Hitung stok sisa setelah transaksi (dari koneksi yang sama)
    8. Commit atomik, return TransactionRecord

    Args:
        fuel_type_id: ID fuel_types (Solar=1, Pertalite=2).
        nominal: Nominal Rupiah yang dibayar konsumen (>0).

    Returns:
        TransactionRecord — record transaksi yang baru dibuat, termasuk
        informasi stok sisa.

    Raises:
        InvalidTransactionAmountError: Jika nominal tidak valid.
        InvalidFuelTypeError: Jika fuel_type_id tidak ditemukan/tidak aktif.
        InsufficientStockError: Jika stok tidak mencukupi.
        sqlite3.Error: Jika gagal insert database.
    """
    _validate_nominal(nominal)

    # Seluruh operasi dalam SATU transaksi = atomic, anti TOCTOU.
    with connection_context() as conn:
        # 1. Ambil data fuel_type & harga jual aktif (untuk validasi + snapshot)
        fuel_row = _get_fuel_type_row(conn, fuel_type_id)
        if fuel_row is None:
            raise InvalidFuelTypeError(fuel_type_id)
        if not fuel_row['is_active']:
            raise InvalidFuelTypeError(
                fuel_type_id,
                f'BBM "{fuel_row["name"]}" (id={fuel_type_id}) sudah tidak '
                f'aktif. Tidak bisa melakukan transaksi.'
            )

        # 2. Snapshot harga — ambil SEKARANG, simpan PERMANEN per baris.
        price_per_liter = float(fuel_row['sell_price'])
        fuel_name = fuel_row['name']

        # 3. Hitung liter terkonversi, lalu BULATKAN ke 2 desimal.
        #    Nilai yang dibulatkan inilah yang akan divalidasi DAN disimpan —
        #    keduanya harus sama. Stok dihitung dari SUM(transactions.liters)
        #    yang berisi nilai rounded, jadi memvalidasi nilai rounded yang
        #    sama menghilangkan drift antara yang dicek dan yang didebet.
        liters = round(nominal / price_per_liter, 2)
        if liters <= 0:
            raise InvalidTransactionAmountError(
                f'Nominal Rp{nominal:,} terlalu kecil untuk '
                f'mendapatkan BBM (harga Rp{price_per_liter:.0f}/L).'
            )

        # 4. Hitung stok saat ini DI DALAM transaksi yang sama.
        #    Reuse logika resmi dari stock.py tapi dalam koneksi ini.
        current_stock = _compute_stock_liters(conn, fuel_type_id)

        # 5. Validasi stok mencukupi memakai nilai liter yang PERSIS akan
        #    disimpan (rounded), sehingga stok tidak pernah menjadi negatif
        #    akibat selisih pembulatan.
        if liters > current_stock:
            raise InsufficientStockError(
                fuel_name=fuel_name,
                stock_liters=current_stock,
                requested_liters=liters,
            )

        # 6. Insert transaksi dengan snapshot harga (transaksi atomik).
        cursor = conn.execute(
            """
            INSERT INTO transactions
                (fuel_type_id, nominal, price_per_liter, liters)
            VALUES (?, ?, ?, ?)
            """,
            (fuel_type_id, nominal, price_per_liter, liters),
        )
        new_id = cursor.lastrowid

        inserted_row = conn.execute(
            """
            SELECT id, fuel_type_id, nominal, price_per_liter, liters, created_at
            FROM transactions WHERE id = ?
            """,
            (new_id,),
        ).fetchone()

        # 7. Hitung stok sisa SETELAH transaksi dari KONEKSI YANG SAMA
        #    (konsisten dengan transaksi yang baru saja di-insert, belum commit).
        remaining_stock = _compute_stock_liters(conn, fuel_type_id)

    record = TransactionRecord(
        id=inserted_row['id'],
        fuel_type_id=inserted_row['fuel_type_id'],
        fuel_name=fuel_name,
        nominal=inserted_row['nominal'],
        price_per_liter=inserted_row['price_per_liter'],
        liters=inserted_row['liters'],
        remaining_stock=remaining_stock,
        created_at=inserted_row['created_at'],
    )

    logger.info(
        'Transaksi #%d: %s Rp%d (%s L) @ Rp%.0f/L | Sisa stok: %.2f L',
        record.id, record.fuel_name, record.nominal,
        record.liters, record.price_per_liter, record.remaining_stock,
    )

    return record


def _compute_stock_liters(
    conn: 'sqlite3.Connection',
    fuel_type_id: int,
) -> float:
    """Menghitung stok liter saat ini dalam koneksi yang sedang aktif.

    Helper internal agar transaksi & adjustment bisa menghitung stok
    DI DALAM transaksi yang sedang berjalan (atomik), bukan membuka
    koneksi baru yang rentan TOCTOU.

    Logika identik dengan `src.services.stock.get_current_stock` agar
    tidak menulis ulang SQL berulang — ini adalah satu-satunya duplikat
    yang diperlukan untuk menjaga atomicity.

    Args:
        conn: Koneksi database aktif (di dalam transaksi).
        fuel_type_id: ID fuel_types.

    Returns:
        Stok liter saat ini (float).
    """
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(r.jerigen_qty * ft.jerigen_size), 0)
            - COALESCE((SELECT SUM(liters) FROM transactions
                        WHERE fuel_type_id = ?), 0)
            + COALESCE((SELECT SUM(liter_correction) FROM stock_adjustments
                        WHERE fuel_type_id = ?), 0) AS current_liters
        FROM restocks r
        JOIN fuel_types ft ON ft.id = r.fuel_type_id
        WHERE r.fuel_type_id = ?
        """,
        (fuel_type_id, fuel_type_id, fuel_type_id),
    ).fetchone()
    return float(row['current_liters'])


def get_transaction_history(
    fuel_type_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[TransactionRecord]:
    """Mengambil riwayat transaksi, diurutkan dari terbaru.

    Args:
        fuel_type_id: Filter berdasarkan jenis BBM (None = semua).
        limit: Maksimal jumlah record (default 100).
        offset: Lompatan record untuk pagination (default 0).

    Returns:
        List[TransactionRecord] — riwayat transaksi, kosong jika belum ada data.

    Raises:
        ValueError: Jika limit/offset tidak valid.
        sqlite3.Error: Jika gagal query database.
    """
    if limit <= 0:
        raise ValueError(f'limit harus > 0, tetapi diberikan {limit}.')
    if offset < 0:
        raise ValueError(f'offset harus >= 0, tetapi diberikan {offset}.')

    where_clause = ''
    params: List = []

    if fuel_type_id is not None:
        with connection_context() as conn:
            fuel_row = conn.execute(
                'SELECT id FROM fuel_types WHERE id = ?',
                (fuel_type_id,),
            ).fetchone()
        if fuel_row is None:
            raise InvalidFuelTypeError(fuel_type_id)
        where_clause = 'WHERE t.fuel_type_id = ?'
        params.append(fuel_type_id)

    params.extend([limit, offset])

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
        ORDER BY t.created_at DESC
        LIMIT ? OFFSET ?
    """

    with connection_context() as conn:
        rows = conn.execute(query, params).fetchall()

    result: List[TransactionRecord] = []
    for row in rows:
        # Hitung stok sisa pada saat query (tidak bisa dihitung historis,
        # jadi 0 sebagai placeholder — modul laporan bisa hitung sendiri)
        result.append(TransactionRecord(
            id=row['id'],
            fuel_type_id=row['fuel_type_id'],
            fuel_name=row['fuel_name'],
            nominal=row['nominal'],
            price_per_liter=row['price_per_liter'],
            liters=row['liters'],
            remaining_stock=0.0,  # Tidak dihitung di sini
            created_at=row['created_at'],
        ))

    return result


