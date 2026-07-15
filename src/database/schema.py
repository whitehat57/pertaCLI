"""Skema database SQLite untuk Pertamini CLI.

Menyediakan fungsi untuk membuat semua tabel dan VIEW yang diperlukan.
Semua operasi idempotent — bisa dijalankan berulang kali tanpa error.
"""

import logging
import sqlite3
from typing import List

from src.database.connection import connection_context

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DDL Statements
# ---------------------------------------------------------------------------

CREATE_FUEL_TYPES = """
CREATE TABLE IF NOT EXISTS fuel_types (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    modal_price     INTEGER NOT NULL CHECK (modal_price > 0),
    jerigen_size    REAL    NOT NULL CHECK (jerigen_size > 0),
    sell_price      REAL    NOT NULL CHECK (sell_price > 0),
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

CREATE_RESTOCKS = """
CREATE TABLE IF NOT EXISTS restocks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fuel_type_id    INTEGER NOT NULL REFERENCES fuel_types(id) ON DELETE RESTRICT,
    jerigen_qty     INTEGER NOT NULL CHECK (jerigen_qty > 0),
    total_cost      INTEGER NOT NULL CHECK (total_cost > 0),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

CREATE_TRANSACTIONS = """
CREATE TABLE IF NOT EXISTS transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fuel_type_id    INTEGER NOT NULL REFERENCES fuel_types(id) ON DELETE RESTRICT,
    nominal         INTEGER NOT NULL CHECK (nominal > 0),
    price_per_liter REAL    NOT NULL CHECK (price_per_liter > 0),
    liters          REAL    NOT NULL CHECK (liters > 0),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

# Kolom liter_correction bisa positif (tambah stok) atau negatif (kurangi stok).
# Tidak boleh 0 — adjustment 0 tidak masuk akal.
# reason WAJIB diisi — ini adalah audit trail immutable.
CREATE_STOCK_ADJUSTMENTS = """
CREATE TABLE IF NOT EXISTS stock_adjustments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fuel_type_id    INTEGER NOT NULL REFERENCES fuel_types(id) ON DELETE RESTRICT,
    liter_correction REAL   NOT NULL CHECK (liter_correction != 0),
    reason          TEXT    NOT NULL CHECK (length(reason) > 0),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

CREATE_EXPENSE_CATEGORIES = """
CREATE TABLE IF NOT EXISTS expense_categories (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL UNIQUE,
    description     TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

CREATE_EXPENSES = """
CREATE TABLE IF NOT EXISTS expenses (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id     INTEGER NOT NULL REFERENCES expense_categories(id) ON DELETE RESTRICT,
    amount          INTEGER NOT NULL CHECK (amount > 0),
    description     TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

CREATE_SCHEMA_VERSION = """
CREATE TABLE IF NOT EXISTS schema_version (
    version         INTEGER PRIMARY KEY,
    applied_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
"""

# ---------------------------------------------------------------------------
# VIEW: stock_levels — komputasi langsung dari tabel pergerakan stok
# ---------------------------------------------------------------------------
# Stok saat ini = total liter dari restok - total liter terjual ± total koreksi
DROP_STOCK_LEVELS_VIEW = "DROP VIEW IF EXISTS stock_levels;"

CREATE_STOCK_LEVELS_VIEW = """
CREATE VIEW IF NOT EXISTS stock_levels AS
WITH
    restock_totals AS (
        SELECT
            fuel_type_id,
            SUM(jerigen_qty * jerigen_size) AS total_restock_liters
        FROM restocks
        JOIN fuel_types ON fuel_types.id = restocks.fuel_type_id
        GROUP BY fuel_type_id
    ),
    transaction_totals AS (
        SELECT
            fuel_type_id,
            SUM(liters) AS total_sold_liters
        FROM transactions
        GROUP BY fuel_type_id
    ),
    adjustment_totals AS (
        SELECT
            fuel_type_id,
            SUM(liter_correction) AS total_adjustment_delta
        FROM stock_adjustments
        GROUP BY fuel_type_id
    )
SELECT
    ft.id               AS fuel_type_id,
    ft.name             AS fuel_name,
    COALESCE(rt.total_restock_liters, 0)
    - COALESCE(tt.total_sold_liters, 0)
    + COALESCE(at.total_adjustment_delta, 0) AS current_liters
FROM fuel_types ft
LEFT JOIN restock_totals rt ON rt.fuel_type_id = ft.id
LEFT JOIN transaction_totals tt ON tt.fuel_type_id = ft.id
LEFT JOIN adjustment_totals at ON at.fuel_type_id = ft.id
WHERE ft.is_active = 1;
"""

# ---------------------------------------------------------------------------
# Daftar semua DDL yang harus dijalankan (urutan penting karena foreign key)
# ---------------------------------------------------------------------------
ALL_DDL_STATEMENTS: List[str] = [
    CREATE_FUEL_TYPES,
    CREATE_RESTOCKS,
    CREATE_TRANSACTIONS,
    CREATE_STOCK_ADJUSTMENTS,
    CREATE_EXPENSE_CATEGORIES,
    CREATE_EXPENSES,
    CREATE_SCHEMA_VERSION,
    DROP_STOCK_LEVELS_VIEW,
    CREATE_STOCK_LEVELS_VIEW,
]


def create_tables() -> None:
    """Membuat semua tabel dan VIEW database jika belum ada.

    Idempotent — aman dijalankan berulang kali.
    Semua operasi dijalankan dalam satu transaksi atomik.

    Raises:
        sqlite3.Error: Jika gagal membuat skema database.
    """
    with connection_context() as conn:
        for ddl in ALL_DDL_STATEMENTS:
            conn.execute(ddl)
            logger.debug('DDL executed: %.60s...', ddl.strip())

    logger.info('Skema database berhasil dibuat/diverifikasi.')