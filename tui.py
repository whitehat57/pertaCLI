"""Launcher TUI Pertamini — antarmuka Textual untuk Termux/Android.

Jalankan dengan:
    python tui.py

Menyiapkan database (idempotent) lalu menjalankan aplikasi Textual.
Presentation layer murni — semua logika bisnis ada di src/services.
"""

import logging
import sys

from src.database.schema import create_tables
from src.database.seed import seed_all


def _setup_logging() -> None:
    """Logging minimal ke stderr agar layar TUI tetap bersih."""
    logging.basicConfig(
        level=logging.WARNING,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        stream=sys.stderr,
    )


def main() -> None:
    """Setup database lalu jalankan aplikasi TUI."""
    _setup_logging()

    # Siapkan DB (aman dijalankan berulang — sama seperti main.py).
    create_tables()
    seed_all()

    # Import di dalam fungsi agar pesan error dependency lebih ramah
    # jika textual belum terpasang.
    try:
        from src.tui.app import PertaminiApp
    except ModuleNotFoundError as e:
        if 'textual' in str(e):
            print(
                'Textual belum terpasang. Pasang dengan:\n'
                '    pip install textual\n'
                'Atau jalankan antarmuka teks lama: python main.py',
                file=sys.stderr,
            )
            sys.exit(1)
        raise

    PertaminiApp().run()


if __name__ == '__main__':
    main()
