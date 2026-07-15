"""Modul Restok — pencatatan pembelian BBM.

Menyediakan fungsi untuk:
- Mencatat restok baru (insert ke tabel restocks)
- Mengambil riwayat restok (list dengan filter opsional)

Setiap restok selalu dalam kelipatan jerigen 35L (integer jumlah jerigen).
Total liter dan total biaya dihitung otomatis dari data fuel_types.
"""

import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from src.database.connection import connection_context

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class RestockRecord:
    """Satu record riwayat restok.

    Attributes:
        id: Primary key.
        fuel_type_id: ID fuel_types.
        fuel_name: Nama BBM (denormalized untuk kemudahan display).
        jerigen_qty: Jumlah jerigen yang diretok.
        total_liters: Total liter (jerigen_qty * jerigen_size).
        total_cost: Total biaya (jerigen_qty * modal_price).
        created_at: Timestamp insert.
    """
    id: int
    fuel_type_id: int
    fuel_name: str
    jerigen_qty: int
    total_liters: float
    total_cost: int
    created_at: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def create_restock(fuel_type_id: int, jerigen_qty: int) -> RestockRecord:
    """Mencatat restok BBM baru.

    Menghitung total_liter (= jerigen_qty * fuel_types.jerigen_size) dan
    total_cost (= jerigen_qty * fuel_types.modal_price) secara otomatis.

    Operasi dijalankan dalam satu transaksi atomik.

    Args:
        fuel_type_id: ID fuel_types (Solar=1, Pertalite=2).
        jerigen_qty: Jumlah jerigen (integer, harus > 0).

    Returns:
        RestockRecord — record restok yang baru dibuat.

    Raises:
        ValueError: Jika:
            - jerigen_qty bukan integer positif
            - fuel_type_id tidak ditemukan atau tidak aktif
        sqlite3.Error: Jika gagal insert ke database.
    """
    _validate_jerigen_qty(jerigen_qty)

    with connection_context() as conn:
        # Ambil data fuel_type
        fuel_row = conn.execute(
            'SELECT id, name, modal_price, jerigen_size, is_active '
            'FROM fuel_types WHERE id = ?',
            (fuel_type_id,),
        ).fetchone()

        if fuel_row is None:
            raise ValueError(
                f'fuel_type_id {fuel_type_id} tidak ditemukan.'
            )

        if not fuel_row['is_active']:
            raise ValueError(
                f'BBM "{fuel_row["name"]}" (id={fuel_type_id}) sudah tidak '
                f'aktif. Tidak bisa melakukan restok.'
            )

        # Hitung otomatis
        total_cost = fuel_row['modal_price'] * jerigen_qty
        total_liters = fuel_row['jerigen_size'] * jerigen_qty

        # Insert
        cursor = conn.execute(
            """
            INSERT INTO restocks (fuel_type_id, jerigen_qty, total_cost)
            VALUES (?, ?, ?)
            """,
            (fuel_type_id, jerigen_qty, total_cost),
        )
        new_id = cursor.lastrowid

        # Ambil created_at (default dari DB)
        inserted_row = conn.execute(
            'SELECT id, fuel_type_id, jerigen_qty, total_cost, created_at '
            'FROM restocks WHERE id = ?',
            (new_id,),
        ).fetchone()

    logger.info(
        'Restok: %s %d jerigen (%.1f L, Rp%d)',
        fuel_row['name'], jerigen_qty, total_liters, total_cost,
    )

    return RestockRecord(
        id=inserted_row['id'],
        fuel_type_id=inserted_row['fuel_type_id'],
        fuel_name=fuel_row['name'],
        jerigen_qty=inserted_row['jerigen_qty'],
        total_liters=total_liters,
        total_cost=inserted_row['total_cost'],
        created_at=inserted_row['created_at'],
    )


def get_restock_history(
    fuel_type_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[RestockRecord]:
    """Mengambil riwayat restok, diurutkan dari terbaru.

    Args:
        fuel_type_id: Filter berdasarkan jenis BBM (None = semua).
        limit: Maksimal jumlah record (default 100).
        offset: Lompatan record untuk pagination (default 0).

    Returns:
        List[RestockRecord] — riwayat restok, kosong jika belum ada data.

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
        # Verifikasi fuel_type_id valid
        with connection_context() as conn:
            fuel_row = conn.execute(
                'SELECT id FROM fuel_types WHERE id = ?',
                (fuel_type_id,),
            ).fetchone()
        if fuel_row is None:
            raise ValueError(
                f'fuel_type_id {fuel_type_id} tidak ditemukan.'
            )
        where_clause = 'WHERE r.fuel_type_id = ?'
        params.append(fuel_type_id)

    params.extend([limit, offset])

    query = f"""
        SELECT
            r.id,
            r.fuel_type_id,
            ft.name AS fuel_name,
            r.jerigen_qty,
            r.total_cost,
            r.created_at
        FROM restocks r
        JOIN fuel_types ft ON ft.id = r.fuel_type_id
        {where_clause}
        ORDER BY r.created_at DESC
        LIMIT ? OFFSET ?
    """

    with connection_context() as conn:
        rows = conn.execute(query, params).fetchall()

        # Ambil jerigen_size untuk setiap fuel_type_id (dalam context yang sama)
        jerigen_cache: dict = {}
        result: List[RestockRecord] = []
        for row in rows:
            ft_id = row['fuel_type_id']
            if ft_id not in jerigen_cache:
                jerigen_cache[ft_id] = float(
                    conn.execute(
                        'SELECT jerigen_size FROM fuel_types WHERE id = ?',
                        (ft_id,),
                    ).fetchone()['jerigen_size']
                )
            result.append(RestockRecord(
                id=row['id'],
                fuel_type_id=ft_id,
                fuel_name=row['fuel_name'],
                jerigen_qty=row['jerigen_qty'],
                total_liters=row['jerigen_qty'] * jerigen_cache[ft_id],
                total_cost=row['total_cost'],
                created_at=row['created_at'],
            ))

    return result


# ---------------------------------------------------------------------------
# Validasi
# ---------------------------------------------------------------------------


def _validate_jerigen_qty(jerigen_qty: int) -> None:
    """Memvalidasi jumlah jerigen.

    Args:
        jerigen_qty: Jumlah jerigen yang akan divalidasi.

    Raises:
        ValueError: Jika jerigen_qty bukan integer positif.
    """
    if not isinstance(jerigen_qty, int):
        raise ValueError(
            f'jumlah jerigen harus berupa bilangan bulat, tetapi diberikan '
            f'"{type(jerigen_qty).__name__}".'
        )
    if jerigen_qty <= 0:
        raise ValueError(
            f'jumlah jerigen harus > 0, tetapi diberikan {jerigen_qty}.'
        )