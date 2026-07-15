"""Screen Status Stok — tabel stok real-time semua BBM."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, DataTable, Label

from src.services.report import get_stock_status

from src.tui.screens.base import BaseScreen
from src.tui.widgets.result_panel import ResultPanel


class StokScreen(BaseScreen):
    """Menampilkan status stok real-time dalam DataTable."""

    SCREEN_TITLE = 'Status Stok'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('STATUS STOK REAL-TIME', classes='screen-title')
            yield DataTable(id='stok-table', zebra_stripes=True)
            yield Button('Muat Ulang', variant='primary', id='reload')
            yield Button('Kembali', id='back')
            yield ResultPanel(id='result')

    def on_mount(self) -> None:
        table = self.query_one('#stok-table', DataTable)
        table.add_columns('BBM', 'Stok (L)', 'Harga/L', 'Nilai Jual', 'Nilai Modal')
        self._load()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'reload':
            self._load()

    def _load(self) -> None:
        table = self.query_one('#stok-table', DataTable)
        result_panel = self.query_one('#result', ResultPanel)
        table.clear()
        try:
            status_list = get_stock_status()
        except Exception as e:  # noqa: BLE001 - tampilkan apa pun ke user
            result_panel.show_error(f'Gagal mengambil data stok: {e}')
            return

        if not status_list:
            result_panel.show_error('Tidak ada data stok.')
            return

        for s in status_list:
            table.add_row(
                s.fuel_name,
                f'{s.current_liters:.2f}',
                f'Rp{s.sell_price:,.0f}',
                f'Rp{s.estimasi_nilai_jual:,}',
                f'Rp{s.estimasi_nilai_modal:,.0f}',
            )
        result_panel.clear_result()
