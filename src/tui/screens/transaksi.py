"""Screen Transaksi Jual — form penjualan BBM."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label

from src.exceptions import (
    InsufficientStockError,
    InvalidFuelTypeError,
    InvalidTransactionAmountError,
    PertaminiError,
)
from src.services.transaction import create_transaction

from src.tui.screens.base import BaseScreen
from src.tui.widgets.fuel_select import FuelSelect
from src.tui.widgets.result_panel import ResultPanel


class TransaksiScreen(BaseScreen):
    """Form transaksi jual: pilih BBM + nominal rupiah."""

    SCREEN_TITLE = 'Transaksi Jual'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('TRANSAKSI JUAL', classes='screen-title')
            yield Label('Jenis BBM:')
            yield FuelSelect(id='fuel')
            yield Label('Nominal Rupiah (contoh: 10000):')
            yield Input(placeholder='10000', type='integer', id='nominal')
            yield Button('Jual', variant='primary', id='submit')
            yield Button('Kembali', id='back')
            yield ResultPanel(id='result')

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'submit':
            self._submit()

    def _submit(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        fuel = self.query_one('#fuel', FuelSelect)
        nominal_input = self.query_one('#nominal', Input)

        raw = nominal_input.value.strip()
        if not raw:
            result_panel.show_error('Nominal tidak boleh kosong.')
            return
        try:
            nominal = int(raw)
        except ValueError:
            result_panel.show_error('Nominal harus berupa angka.')
            return
        if nominal < 1:
            result_panel.show_error('Nominal harus >= 1.')
            return

        try:
            record = create_transaction(fuel.fuel_type_id, nominal)
        except (
            InvalidTransactionAmountError,
            InsufficientStockError,
            InvalidFuelTypeError,
            PertaminiError,
        ) as e:
            result_panel.show_error(str(e))
            return

        result_panel.show_success([
            'Transaksi berhasil!',
            f'BBM       : {record.fuel_name}',
            f'Nominal   : Rp{record.nominal:,}',
            f'Liter     : {record.liters} L',
            f'Harga/L   : Rp{record.price_per_liter:,.0f}',
            f'Sisa stok : {record.remaining_stock:.2f} L',
        ])
        nominal_input.value = ''
