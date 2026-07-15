"""Modul Backup — mencadangkan database SQLite ke folder lain.

Meng-copy file `.db` aktif ke folder backup dengan timestamp.
Tidak menghapus/memindahkan file asli.
"""

import logging
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List

from src.config.constants import (
    BACKUP_DIR,
    BACKUP_DATETIME_FORMAT,
    BACKUP_FILENAME_PREFIX,
    DB_DIR,
    DB_FILENAME,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class BackupResult:
    """Hasil operasi backup.

    Attributes:
        success: Apakah backup berhasil.
        source_path: Path file database asli.
        dest_path: Path file backup yang dibuat.
        message: Pesan hasil (berhasil/gagal).
    """
    success: bool
    source_path: str
    dest_path: str
    message: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def backup_database() -> BackupResult:
    """Meng-copy database SQLite ke folder backup dengan timestamp.

    Membuat folder backup otomatis jika belum ada.
    Nama file: pertamini_backup_YYYYMMDD_HHMMSS.db

    Returns:
        BackupResult — hasil operasi backup.

    Raises:
        Tidak melempar exception — error diffile ke BackupResult.message
        agar tidak crash menu utama.
    """
    source_path = Path(DB_DIR) / DB_FILENAME
    backup_dir = Path(BACKUP_DIR)

    # Cek file sumber
    if not source_path.exists():
        return BackupResult(
            success=False,
            source_path=str(source_path),
            dest_path='',
            message=f'File database tidak ditemukan: {source_path}',
        )

    # Buat folder backup jika belum ada
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError as e:
        return BackupResult(
            success=False,
            source_path=str(source_path),
            dest_path=str(backup_dir),
            message=f'Tidak punya izin membuat folder backup: {e}',
        )

    # Generate nama file dengan timestamp
    timestamp = datetime.now().strftime(BACKUP_DATETIME_FORMAT)
    dest_filename = f'{BACKUP_FILENAME_PREFIX}{timestamp}.db'
    dest_path = backup_dir / dest_filename

    # Copy file
    try:
        # Tutup semua koneksi dengan melakukan backup via SQLite
        # backup API untuk konsistensi data
        import sqlite3
        src_conn = sqlite3.connect(str(source_path))
        dest_conn = sqlite3.connect(str(dest_path))
        src_conn.backup(dest_conn)
        dest_conn.close()
        src_conn.close()
    except (PermissionError, OSError, sqlite3.Error) as e:
        return BackupResult(
            success=False,
            source_path=str(source_path),
            dest_path=str(dest_path),
            message=f'Gagal melakukan backup: {e}',
        )

    logger.info('Backup berhasil: %s -> %s', source_path, dest_path)
    return BackupResult(
        success=True,
        source_path=str(source_path),
        dest_path=str(dest_path),
        message=f'Backup berhasil! File: {dest_filename}',
    )


def list_backups() -> List[str]:
    """Mendaftar semua file backup yang ada di folder backup.

    Returns:
        List of str — nama file backup, diurutkan dari terbaru.
        Kosong jika folder backup tidak ada atau tidak ada backup.
    """
    backup_dir = Path(BACKUP_DIR)

    if not backup_dir.exists():
        return []

    files = sorted(
        [f.name for f in backup_dir.iterdir()
         if f.is_file() and f.suffix == '.db' and f.name.startswith(BACKUP_FILENAME_PREFIX)],
        reverse=True,
    )
    return files