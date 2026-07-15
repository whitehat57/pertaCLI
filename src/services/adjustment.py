"""Modul Stock Adjustment — koreksi stok manual dengan audit trail.

Setiap adjustment bersifat IMMUTABLE — tidak bisa di-edit atau dihapus.
Jika ada kesalahan input, buat adjustment baru yang mengoreksi kembali.

Adjustment menggunakan `liter_correction` yang bisa positif (tambah stok)
atau negatif (kurangi stok). Nilai 0 ditolak.

Alasan (reason) WAJIB diisi — ini adalah audit trail untuk lacak
mengapa estimasi sistem tidak sesuai dengan kondisi fisik riil.
"""

import logging
from dataclasses import dataclass
from typing import List, Optional

from src.database.connection import connection_context
from src.exceptions import (
    InvalidFuelTypeError,
    MissingAdjustmentReasonError,
    NegativeStockResultError,
    ZeroAdjustmentError,
)
from src.services.stock import get_current_stock

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class AdjustmentRecord:
    """Satu record riwayat stock adjustment.

    Attributes:
        id: Primary key.
        fuel_type_id: ID fuel_types.
        fuel_name: Nama BBM (denormalized).
        liter_correction: Koreksi dalam liter (positif=tambah, negatif=kurang).
        reason: Alasan koreksi (wajib diisi).
        stock_before: Stok liter sebelum adjustment.
        stock_after: Stok liter setelah adjustment.
        created_at: Timestamp adjustment.
    """
    id: int
    fuel_type_id: int
    fuel_name: str
    liter_correction: float
    reason: str
    stock_before: float
    stock_after: float
    created_at: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create_stock_adjustment(
    fuel_type_id: int,
    liter_correction: float,
    reason: str,
) -> AdjustmentRecord:
    """Mencatat koreksi stok manual.

    Args:
        fuel_type_id: ID fuel_types (Solar=1, Pertalite=2).
        liter_correction: Koreksi liter (positif=tambah, negatif=kurang).
            Tidak boleh 0.
        reason: Alasan koreksi. WAJIB diisi, tidak boleh string kosong.

    Returns:
        AdjustmentRecord — record adjustment yang baru dibuat, termasuk
        informasi stok sebelum dan sesudah.

    Raises:
        InvalidFuelTypeError: Jika fuel_type_id tidak ditemukan/tidak aktif.
        MissingAdjustmentReasonError: Jika reason kosong atau hanya spasi.
        ZeroAdjustmentError: Jika liter_correction == 0.
        sqlite3.Error: Jika gagal insert database.
    """
    _validate_reason(reason)
    _validate_correction(liter_correction)

    # Ambil stok SEBELUM adjustment
    stock_before = get_current_stock(fuel_type_id)

    with connection_context() as conn:
        fuel_row = conn.execute(
            'SELECT id, name, is_active FROM fuel_types WHERE id = ?',
            (fuel_type_id,),
        ).fetchone()

        if fuel_row is None:
            raise InvalidFuelTypeError(fuel_type_id)

        if not fuel_row['is_active']:
            raise InvalidFuelTypeError(
                fuel_type_id,
                f'BBM "{fuel_row["name"]}" (id={fuel_type_id}) sudah tidak '
                f'aktif. Tidak bisa melakukan adjustment.'
            )

        # Tegakkan invariant: stok tidak boleh menjadi negatif.
        # Raise DI DALAM transaksi = context manager rollback, INSERT tidak
        # pernah ter-commit.
        projected_stock = stock_before + liter_correction
        if projected_stock < 0:
            raise NegativeStockResultError(
                fuel_name=fuel_row['name'],
                stock_before=stock_before,
                delta=liter_correction,
                stock_after=projected_stock,
            )

        cursor = conn.execute(
            """
            INSERT INTO stock_adjustments
                (fuel_type_id, liter_correction, reason)
            VALUES (?, ?, ?)
            """,
            (fuel_type_id, liter_correction, reason.strip()),
        )
        new_id = cursor.lastrowid

        # Ambil record adjustment yang baru dibuat via id spesifik (bukan
        # MAX(id) yang bisa mengambil baris proses lain).
        inserted = conn.execute(
            'SELECT id, fuel_type_id, liter_correction, reason, created_at '
            'FROM stock_adjustments WHERE id = ?',
            (new_id,),
        ).fetchone()

    # Stok SETELAH adjustment (otomatis berubah karena get_current_stock
    # sudah include stock_adjustments via JOIN + SUM(liter_correction))
    stock_after = get_current_stock(fuel_type_id)

    fuel_name = fuel_row['name']
    logger.info(
        'Adjustment %s: %.1f L (%s) | Stok: %.1f -> %.1f L',
        fuel_name, liter_correction, reason,
        stock_before, stock_after,
    )

    return AdjustmentRecord(
        id=inserted['id'],
        fuel_type_id=inserted['fuel_type_id'],
        fuel_name=fuel_name,
        liter_correction=inserted['liter_correction'],
        reason=inserted['reason'],
        stock_before=round(stock_before, 2),
        stock_after=round(stock_after, 2),
        created_at=inserted['created_at'],
    )


def get_adjustment_history(
    fuel_type_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[AdjustmentRecord]:
    """Mengambil riwayat stock adjustment, diurutkan dari terbaru.

    Args:
        fuel_type_id: Filter berdasarkan jenis BBM (None = semua).
        limit: Maksimal jumlah record (default 100).
        offset: Lompatan record untuk pagination (default 0).

    Returns:
        List[AdjustmentRecord] — riwayat adjustment, kosong jika belum ada.

    Raises:
        ValueError: Jika limit/offset tidak valid.
        InvalidFuelTypeError: Jika fuel_type_id tidak ditemukan.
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
        where_clause = 'WHERE sa.fuel_type_id = ?'
        params.append(fuel_type_id)

    params.extend([limit, offset])

    query = f"""
        SELECT
            sa.id,
            sa.fuel_type_id,
            ft.name AS fuel_name,
            sa.liter_correction,
            sa.reason,
            sa.created_at
        FROM stock_adjustments sa
        JOIN fuel_types ft ON ft.id = sa.fuel_type_id
        {where_clause}
        ORDER BY sa.created_at DESC
        LIMIT ? OFFSET ?
    """

    with connection_context() as conn:
        rows = conn.execute(query, params).fetchall()

    result: List[AdjustmentRecord] = []
    for row in rows:
        # Hitung stock_before tidak bisa historis di sini,
        # jadi diisi 0 — modul laporan bisa hitung sendiri
        result.append(AdjustmentRecord(
            id=row['id'],
            fuel_type_id=row['fuel_type_id'],
            fuel_name=row['fuel_name'],
            liter_correction=float(row['liter_correction']),
            reason=row['reason'],
            stock_before=0.0,
            stock_after=0.0,
            created_at=row['created_at'],
        ))

    return result


# ---------------------------------------------------------------------------
# Validasi
# ---------------------------------------------------------------------------


def _validate_reason(reason: str) -> None:
    """Memvalidasi alasan adjustment.

    Args:
        reason: Alasan yang akan divalidasi.

    Raises:
        MissingAdjustmentReasonError: Jika reason kosong atau hanya spasi.
    """
    if not isinstance(reason, str) or not reason.strip():
        raise MissingAdjustmentReasonError()


def _validate_correction(correction: float) -> None:
    """Memvalidasi nilai liter_correction.

    Args:
        correction: Nilai koreksi yang akan divalidasi.

    Raises:
        ZeroAdjustmentError: Jika correction == 0.
    """
    if not isinstance(correction, (int, float)):
        raise ZeroAdjustmentError()

    if correction == 0:
        raise ZeroAdjustmentError()