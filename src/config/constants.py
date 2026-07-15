"""Konstanta bisnis aplikasi Pertamini CLI.

Semua magic values didefinisikan di sini, bukan hardcoded di file lain.
"""

from typing import Final, List, Tuple

# ---------------------------------------------------------------------------
# Ukuran jerigen BBM (liter)
# ---------------------------------------------------------------------------
JERIGEN_SIZE_LITERS: Final[float] = 35.0

# ---------------------------------------------------------------------------
# Data fuel_types: (nama, harga_modal_per_jerigen, ukuran_jerigen, markup_persen)
# ---------------------------------------------------------------------------
# Harga jual per liter = (harga_modal / ukuran_jerigen) * (1 + markup_persen/100)
FUEL_TYPES_SEED: Final[List[Tuple[str, int, float, float]]] = [
    ('Solar',     238_000, JERIGEN_SIZE_LITERS, 10.0),
    ('Pertalite', 350_000, JERIGEN_SIZE_LITERS, 10.0),
]

# ---------------------------------------------------------------------------
# Kategori expense (fixed, bukan dinamis)
# ---------------------------------------------------------------------------
EXPENSE_CATEGORIES_SEED: Final[List[Tuple[str, str]]] = [
    ('Listrik',     'Biaya listrik operasional'),
    ('Sewa',        'Biaya sewa tempat'),
    ('Maintenance', 'Biaya perawatan dan perbaikan'),
    ('Ongkos',      'Biaya transportasi dan pengiriman'),
    ('Lain-lain',   'Biaya operasional lainnya'),
]

# ---------------------------------------------------------------------------
# Konfigurasi database
# ---------------------------------------------------------------------------
DB_FILENAME: Final[str] = 'pertamini.db'
DB_DIR: Final[str] = 'data'

# ---------------------------------------------------------------------------
# Konfigurasi SQLite PRAGMA
# ---------------------------------------------------------------------------
PRAGMA_FOREIGN_KEYS: Final[str] = 'ON'
PRAGMA_JOURNAL_MODE: Final[str] = 'WAL'
PRAGMA_BUSY_TIMEOUT: Final[int] = 5000

# ---------------------------------------------------------------------------
# Konfigurasi Backup
# ---------------------------------------------------------------------------
BACKUP_DIR: Final[str] = 'backup'
BACKUP_FILENAME_PREFIX: Final[str] = 'pertamini_backup_'
BACKUP_DATETIME_FORMAT: Final[str] = '%Y%m%d_%H%M%S'
