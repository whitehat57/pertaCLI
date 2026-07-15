"""Modul Stock Tracking — perhitungan stok dan konversi harga.

Menyediakan fungsi untuk:
- Menghitung stok liter saat ini per jenis BBM (via agregasi multi-tabel)
- Konversi Rupiah ↔ Liter berdasarkan harga jual aktif
- Query data fuel_types (dipakai ulang oleh modul lain)

WARNING:
    Satu-satunya fungsi yang boleh menghitung stok adalah yang ada di modul ini.
    Modul lain WAJIB memanggil `get_current_stock()` / `get_all_stock_levels()`,
    tidak boleh menulis query SUM sendiri.
"""

import logging
import sqlite3
from dataclasses import dataclass
from typing import List, Optional

from src.database.connection import connection_context

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class FuelTypeInfo:
    """Informasi lengkap satu jenis BBM dari tabel fuel_types.

    Attributes:
        id: Primary key.
        name: Nama BBM (misal 'Solar', 'Pertalite').
        modal_price: Harga modal per jerigen (Rupiah).
        jerigen_size: Ukuran jerigen dalam liter.
        sell_price: Harga jual per liter (Rupiah).
        is_active: Apakah jenis BBM masih aktif.
    """
    id: int
    name: str
    modal_price: int
    jerigen_size: float
    sell_price: float
    is_active: bool


@dataclass
class StockLevel:
    """Stok terkini satu jenis BBM.

    Attributes:
        fuel_type_id: ID fuel_types.
        fuel_name: Nama BBM.
        current_liters: Stok liter saat ini.
    """
    fuel_type_id: int
    fuel_name: str
    current_liters: float


# ---------------------------------------------------------------------------
# Query helpers (internal)
# ---------------------------------------------------------------------------


def _get_fuel_type_row(conn: sqlite3.Connection,
                       fuel_type_id: int) -> Optional[sqlite3.Row]:
    """Mengambil satu baris fuel_types berdasarkan ID.

    Args:
        conn: Koneksi database aktif.
        fuel_type_id: ID fuel_types yang dicari.

    Returns:
        sqlite3.Row jika ditemukan, None jika tidak.
    """
    return conn.execute(
        'SELECT id, name, modal_price, jerigen_size, sell_price, is_active '
        'FROM fuel_types WHERE id = ?',
        (fuel_type_id,),
    ).fetchone()


# ---------------------------------------------------------------------------
# Public API — Konversi harga
# ---------------------------------------------------------------------------


def get_sell_price(fuel_type_id: int) -> float:
    """Mengambil harga jual per liter untuk jenis BBM tertentu.

    Args:
        fuel_type_id: ID fuel_types.

    Returns:
        Harga jual per liter dalam Rupiah.

    Raises:
        ValueError: Jika fuel_type_id tidak ditemukan atau tidak aktif.
        sqlite3.Error: Jika gagal query database.
    """
    with connection_context() as conn:
        row = _get_fuel_type_row(conn, fuel_type_id)

    if row is None:
        raise ValueError(f'fuel_type_id {fuel_type_id} tidak ditemukan.')
    if not row['is_active']:
        raise ValueError(
            f'fuel_type "{row["name"]}" (id={fuel_type_id}) sudah tidak aktif.'
        )

    return float(row['sell_price'])


def rupiah_to_liter(fuel_type_id: int, nominal_rupiah: int) -> float:
    """Mengkonversi nominal Rupiah ke liter BBM.

    Args:
        fuel_type_id: ID fuel_types.
        nominal_rupiah: Jumlah uang dalam Rupiah (harus > 0).

    Returns:
        Jumlah liter (float, 2 desimal).

    Raises:
        ValueError: Jika nominal_rupiah <= 0 atau fuel_type_id tidak valid.
        sqlite3.Error: Jika gagal query database.
    """
    if nominal_rupiah <= 0:
        raise ValueError(
            f'nominal_rupiah harus > 0, tetapi diberikan {nominal_rupiah}.'
        )

    sell_price = get_sell_price(fuel_type_id)
    liters = nominal_rupiah / sell_price
    return round(liters, 2)


def liter_to_rupiah(fuel_type_id: int, liters: float) -> int:
    """Mengkonversi liter BBM ke nilai Rupiah (pembulatan ke bawah).

    Args:
        fuel_type_id: ID fuel_types.
        liters: Jumlah liter (harus > 0).

    Returns:
        Nilai Rupiah (integer, pembulatan ke bawah).

    Raises:
        ValueError: Jika liters <= 0 atau fuel_type_id tidak valid.
        sqlite3.Error: Jika gagal query database.
    """
    if liters <= 0:
        raise ValueError(
            f'liters harus > 0, tetapi diberikan {liters}.'
        )

    sell_price = get_sell_price(fuel_type_id)
    rupiah = int(liters * sell_price)
    return rupiah


# ---------------------------------------------------------------------------
# Public API — Stok
# ---------------------------------------------------------------------------


def get_current_stock(fuel_type_id: int) -> float:
    """Menghitung stok liter saat ini untuk satu jenis BBM.

    Formula:
        stok = total_liter_restok - total_liter_terjual + total_koreksi_adjustment

    Tabel yang belum berisi data (transactions, stock_adjustments) otomatis
    di-handle via COALESCE — tidak menyebabkan NULL atau error.

    Args:
        fuel_type_id: ID fuel_types.

    Returns:
        Stok liter saat ini (float). Nilai 0 jika tidak ada pergerakan stok.

    Raises:
        ValueError: Jika fuel_type_id tidak ditemukan.
        sqlite3.Error: Jika gagal query database.
    """
    query = """
        SELECT
            COALESCE(rt.total_restock_liters, 0)
            - COALESCE(tt.total_sold_liters, 0)
            + COALESCE(at.total_adjustment_delta, 0) AS current_liters
        FROM fuel_types ft
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(jerigen_qty * jerigen_size) AS total_restock_liters
            FROM restocks
            JOIN fuel_types ON fuel_types.id = restocks.fuel_type_id
            WHERE fuel_type_id = ?
            GROUP BY fuel_type_id
        ) rt ON rt.fuel_type_id = ft.id
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(liters) AS total_sold_liters
            FROM transactions
            WHERE fuel_type_id = ?
            GROUP BY fuel_type_id
        ) tt ON tt.fuel_type_id = ft.id
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(liter_correction) AS total_adjustment_delta
            FROM stock_adjustments
            WHERE fuel_type_id = ?
            GROUP BY fuel_type_id
        ) at ON at.fuel_type_id = ft.id
        WHERE ft.id = ?
    """

    with connection_context() as conn:
        fuel_row = _get_fuel_type_row(conn, fuel_type_id)
        if fuel_row is None:
            raise ValueError(
                f'fuel_type_id {fuel_type_id} tidak ditemukan.'
            )

        row = conn.execute(
            query, (fuel_type_id, fuel_type_id, fuel_type_id, fuel_type_id)
        ).fetchone()

    return float(row['current_liters'])


def get_all_stock_levels() -> List[StockLevel]:
    """Menghitung stok liter untuk semua jenis BBM aktif.

    Returns:
        List[StockLevel] — daftar stok per jenis BBM.
        Urutan: berdasarkan fuel_types.id.

    Raises:
        sqlite3.Error: Jika gagal query database.
    """
    query = """
        SELECT
            ft.id               AS fuel_type_id,
            ft.name             AS fuel_name,
            COALESCE(rt.total_restock_liters, 0)
            - COALESCE(tt.total_sold_liters, 0)
            + COALESCE(at.total_adjustment_delta, 0) AS current_liters
        FROM fuel_types ft
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(jerigen_qty * jerigen_size) AS total_restock_liters
            FROM restocks
            JOIN fuel_types ON fuel_types.id = restocks.fuel_type_id
            GROUP BY fuel_type_id
        ) rt ON rt.fuel_type_id = ft.id
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(liters) AS total_sold_liters
            FROM transactions
            GROUP BY fuel_type_id
        ) tt ON tt.fuel_type_id = ft.id
        LEFT JOIN (
            SELECT
                fuel_type_id,
                SUM(liter_correction) AS total_adjustment_delta
            FROM stock_adjustments
            GROUP BY fuel_type_id
        ) at ON at.fuel_type_id = ft.id
        WHERE ft.is_active = 1
        ORDER BY ft.id
    """

    with connection_context() as conn:
        rows = conn.execute(query).fetchall()

    return [
        StockLevel(
            fuel_type_id=row['fuel_type_id'],
            fuel_name=row['fuel_name'],
            current_liters=float(row['current_liters']),
        )
        for row in rows
    ]