"""Screen Riwayat Transaksi — tabel transaksi dengan filter BBM."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, DataTable, Label, RadioButton, RadioSet

from src.services.report import get_transaction_history

from src.tui.screens.base import BaseScreen
from src.tui.widgets.result_panel import ResultPanel


class RiwayatScreen(BaseScreen):
    """Riwayat transaksi dalam DataTable, bisa difilter per jenis BBM."""

    SCREEN_TITLE = 'Riwayat Transaksi'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('RIWAYAT TRANSAKSI', classes='screen-title')
            yield Label('Filter:')
            yield RadioSet(
                RadioButton('Semua', value=True, id='f-semua'),
                RadioButton('Solar', id='f-solar'),
                RadioButton('Pertalite', id='f-pertalite'),
                id='filter',
            )
            yield Button('Muat', variant='primary', id='submit')
            yield Button('Kembali', id='back')
            yield DataTable(id='table')
            yield ResultPanel(id='result')

    def on_mount(self) -> None:
        table = self.query_one('#table', DataTable)
        table.add_columns('ID', 'BBM', 'Nominal', 'Liter', 'Harga/L', 'Tanggal')
        self._load()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'submit':
            self._load()

    def _selected_fuel_id(self) -> int | None:
        """0=Semua (None), 1=Solar, 2=Pertalite."""
        index = self.query_one('#filter', RadioSet).pressed_index
        if index in (None, 0):
            return None
        return index  # 1 = Solar, 2 = Pertalite

    def _load(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        result_panel.clear_result()
        table = self.query_one('#table', DataTable)
        table.clear()

        try:
            rows = get_transaction_history(
                fuel_type_id=self._selected_fuel_id(), limit=50
            )
        except Exception as e:  # noqa: BLE001 — tampilkan apa pun ke panel
            result_panel.show_error(str(e))
            return

        if not rows:
            result_panel.show_error('Tidak ada transaksi.')
            return

        for t in rows:
            table.add_row(
                str(t.id),
                t.fuel_name,
                f'Rp{t.nominal:,}',
                f'{t.liters:.2f}',
                f'Rp{t.price_per_liter:,.0f}',
                t.created_at[:19],
            )
