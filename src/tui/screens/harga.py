"""Screen Update Harga Jual — mengubah sell_price per liter."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label

from src.exceptions import InvalidFuelTypeError, InvalidPriceError, PertaminiError
from src.services.price import update_fuel_price

from src.tui.screens.base import BaseScreen
from src.tui.widgets.fuel_select import FuelSelect
from src.tui.widgets.result_panel import ResultPanel


class HargaScreen(BaseScreen):
    """Form update harga jual: pilih BBM + harga baru per liter."""

    SCREEN_TITLE = 'Update Harga Jual'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('UPDATE HARGA JUAL', classes='screen-title')
            yield Label('Berlaku untuk transaksi BARU saja.')
            yield Label('Jenis BBM:')
            yield FuelSelect(id='fuel')
            yield Label('Harga jual baru per liter:')
            yield Input(placeholder='7500', type='number', id='price')
            yield Button('Update Harga', variant='primary', id='submit')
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
        price_input = self.query_one('#price', Input)

        raw = price_input.value.strip()
        if not raw:
            result_panel.show_error('Harga tidak boleh kosong.')
            return
        try:
            new_price = float(raw)
        except ValueError:
            result_panel.show_error('Harga harus berupa angka.')
            return
        if new_price <= 0:
            result_panel.show_error('Harga harus > 0.')
            return

        try:
            message = update_fuel_price(fuel.fuel_type_id, new_price)
        except (InvalidFuelTypeError, InvalidPriceError, PertaminiError) as e:
            result_panel.show_error(str(e))
            return

        result_panel.show_success(['Harga diupdate!', message])
        price_input.value = ''
