"""PertaminiApp — aplikasi Textual TUI untuk pertaCLI.

Presentation layer baru, mobile-first untuk Termux. TIDAK ada logika bisnis
di sini — semua memanggil service yang sudah ada lewat masing-masing screen.
"""

from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, ListItem, ListView, Label

from src.tui.screens.transaksi import TransaksiScreen
from src.tui.screens.stok import StokScreen
from src.tui.screens.restok import RestokScreen
from src.tui.screens.adjustment import AdjustmentScreen
from src.tui.screens.expense import ExpenseScreen
from src.tui.screens.laporan import LaporanScreen
from src.tui.screens.riwayat import RiwayatScreen
from src.tui.screens.harga import HargaScreen
from src.tui.screens.backup import BackupScreen


# (label menu, kelas screen) — urutan mengikuti main.py lama.
_MENU = [
    ('Transaksi Jual', TransaksiScreen),
    ('Lihat Status Stok', StokScreen),
    ('Restok BBM', RestokScreen),
    ('Koreksi Stok (Adjustment)', AdjustmentScreen),
    ('Catat Biaya Operasional', ExpenseScreen),
    ('Laporan (Harian & Bulanan)', LaporanScreen),
    ('Riwayat Transaksi', RiwayatScreen),
    ('Update Harga Jual', HargaScreen),
    ('Backup Database', BackupScreen),
]


class PertaminiApp(App):
    """Aplikasi TUI utama."""

    CSS_PATH = str(Path(__file__).parent / 'theme.tcss')
    TITLE = 'Pertamini'
    SUB_TITLE = 'Manajemen Pertamini — Termux'

    BINDINGS = [
        Binding('q', 'request_quit', 'Keluar'),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id='menu-list'):
            yield Label('  Menu Utama', id='menu-title')
            yield ListView(
                *[
                    ListItem(Label(f'{i + 1}. {label}'), id=f'menu-{i}')
                    for i, (label, _screen) in enumerate(_MENU)
                ],
                id='menu',
            )
        yield Footer()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Membuka screen sesuai item menu yang dipilih."""
        item_id = event.item.id or ''
        if not item_id.startswith('menu-'):
            return
        index = int(item_id.removeprefix('menu-'))
        _label, screen_cls = _MENU[index]
        self.push_screen(screen_cls())

    def action_request_quit(self) -> None:
        """Keluar dari aplikasi."""
        self.exit()


def run() -> None:
    """Menjalankan aplikasi TUI."""
    PertaminiApp().run()
