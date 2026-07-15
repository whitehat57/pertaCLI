"""Entry point aplikasi Pertamini CLI.

Menjalankan setup database dan seed data awal.
Panggil dengan: python -m src
"""

import logging
import sys

from src.database.schema import create_tables
from src.database.seed import seed_all


def _setup_logging() -> None:
    """Mengkonfigurasi logging level INFO ke stderr."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        stream=sys.stderr,
    )


def main() -> None:
    """Fungsi utama: setup skema database + seed data awal."""
    _setup_logging()
    logger = logging.getLogger(__name__)

    logger.info('=== Pertamini CLI — Setup Database ===')

    try:
        # Langkah 1: Buat tabel dan VIEW
        logger.info('(1/2) Membuat skema database...')
        create_tables()
        logger.info(' Skema database OK.')

        # Langkah 2: Seed data awal
        logger.info('(2/2) Menambahkan seed data...')
        inserted = seed_all()
        logger.info(' Seed data selesai (%d baris baru).', inserted)

        logger.info('=== Setup selesai! Database siap digunakan. ===')

    except Exception as e:
        logger.error('Setup gagal: %s', str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()