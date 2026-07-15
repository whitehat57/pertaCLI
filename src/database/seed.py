"""Seed data awal untuk database Pertamini CLI.

Menyediakan fungsi idempotent untuk mengisi data referensi:
- fuel_types (Solar, Pertalite) dengan harga jual = modal + 10%
- expense_categories (5 kategori fixed)
"""

import logging
import sqlite3
from typing import List, Tuple

from src.config.constants import FUEL_TYPES_SEED, EXPENSE_CATEGORIES_SEED
from src.database.connection import connection_context

logger = logging.getLogger(__name__)


def _calculate_sell_price(modal_price: int, jerigen_size: float,
                          markup_persen: float) -> float:
    """Menghitung harga jual per liter berdasarkan modal dan markup.

    Rumus: (harga_modal / ukuran_jerigen) * (1 + markup_persen / 100)

    Args:
        modal_price: Harga modal per jerigen (dalam Rupiah).
        jerigen_size: Ukuran jerigen dalam liter.
        markup_persen: Persentase markup harga jual.

    Returns:
        Harga jual per liter (dalam Rupiah, dua desimal).
    """
    modal_per_liter = modal_price / jerigen_size
    return round(modal_per_liter * (1 + markup_persen / 100), 2)


def seed_fuel_types(conn: sqlite3.Connection) -> int:
    """Seed data fuel_types jika belum ada.

    Idempotent — hanya insert baris yang belum ada (cek berdasarkan nama).

    Args:
        conn: Koneksi database aktif.

    Returns:
        Jumlah baris yang berhasil di-insert.

    Raises:
        sqlite3.Error: Jika gagal melakukan insert.
    """
    inserted = 0
    for name, modal_price, jerigen_size, markup_persen in FUEL_TYPES_SEED:
        existing = conn.execute(
            'SELECT id FROM fuel_types WHERE name = ?', (name,)
        ).fetchone()

        if existing is not None:
            logger.debug('fuel_type "%s" already exists, skipping.', name)
            continue

        sell_price = _calculate_sell_price(modal_price, jerigen_size,
                                           markup_persen)
        conn.execute(
            """
            INSERT INTO fuel_types (name, modal_price, jerigen_size, sell_price)
            VALUES (?, ?, ?, ?)
            """,
            (name, modal_price, jerigen_size, sell_price),
        )
        inserted += 1
        logger.info('Seeded fuel_type: %s (sell_price=%.2f/L)', name,
                    sell_price)

    return inserted


def seed_expense_categories(conn: sqlite3.Connection) -> int:
    """Seed data expense_categories jika belum ada.

    Idempotent — hanya insert baris yang belum ada (cek berdasarkan nama).

    Args:
        conn: Koneksi database aktif.

    Returns:
        Jumlah baris yang berhasil di-insert.

    Raises:
        sqlite3.Error: Jika gagal melakukan insert.
    """
    inserted = 0
    for name, description in EXPENSE_CATEGORIES_SEED:
        existing = conn.execute(
            'SELECT id FROM expense_categories WHERE name = ?', (name,)
        ).fetchone()

        if existing is not None:
            logger.debug('expense_category "%s" already exists, skipping.',
                         name)
            continue

        conn.execute(
            """
            INSERT INTO expense_categories (name, description)
            VALUES (?, ?)
            """,
            (name, description),
        )
        inserted += 1
        logger.info('Seeded expense_category: %s', name)

    return inserted


def seed_all() -> int:
    """Menjalankan semua seed data dalam satu transaksi.

    Returns:
        Total jumlah baris yang berhasil di-insert.

    Raises:
        sqlite3.Error: Jika gagal melakukan seed.
    """
    total_inserted = 0

    with connection_context() as conn:
        total_inserted += seed_fuel_types(conn)
        total_inserted += seed_expense_categories(conn)

    logger.info('Seed data selesai. Total baris baru: %d', total_inserted)
    return total_inserted