"""Manajemen koneksi database SQLite.

Menyediakan context manager untuk koneksi database yang aman,
dengan konfigurasi PRAGMA yang sesuai untuk aplikasi Pertamini CLI.
"""

import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Iterator

from src.config.constants import (
    DB_DIR,
    DB_FILENAME,
    PRAGMA_BUSY_TIMEOUT,
    PRAGMA_FOREIGN_KEYS,
    PRAGMA_JOURNAL_MODE,
)

logger = logging.getLogger(__name__)


def _get_db_path() -> Path:
    """Mengembalikan path lengkap file database SQLite.

    Returns:
        Path objek menuju file database.
    """
    return Path(DB_DIR) / DB_FILENAME


def get_connection() -> sqlite3.Connection:
    """Membuka dan mengembalikan koneksi SQLite dengan PRAGMA yang sudah diset.

    Returns:
        sqlite3.Connection objek dengan konfigurasi PRAGMA aktif.

    Raises:
        sqlite3.Error: Jika gagal membuka koneksi database.
    """
    db_path = _get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(f'PRAGMA foreign_keys = {PRAGMA_FOREIGN_KEYS}')
    conn.execute(f'PRAGMA journal_mode = {PRAGMA_JOURNAL_MODE}')
    conn.execute(f'PRAGMA busy_timeout = {PRAGMA_BUSY_TIMEOUT}')

    logger.debug('Koneksi database terbuka: %s', db_path)
    return conn


@contextmanager
def connection_context() -> Iterator[sqlite3.Connection]:
    """Context manager untuk koneksi database.

    Menjamin koneksi selalu ditutup setelah digunakan,
    dan melakukan rollback jika terjadi error.

    Yields:
        sqlite3.Connection objek.

    Contoh:
        with connection_context() as conn:
            conn.execute('SELECT 1')
    """
    conn = None
    try:
        conn = get_connection()
        yield conn
        conn.commit()
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()
            logger.debug('Koneksi database ditutup.')