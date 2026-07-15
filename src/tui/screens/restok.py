"""Screen Restok — form penambahan stok BBM per jerigen."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label

from src.exceptions import InvalidFuelTypeError, PertaminiError
from src.services.restock import create_restock

from src.tui.screens.base import BaseScreen
from src.tui.widgets.fuel_select import FuelSelect
from src.tui.widgets.result_panel import ResultPanel


class RestokScreen(BaseScreen):
    """Form restok: pilih BBM + jumlah jerigen."""

    SCREEN_TITLE = 'Restok BBM'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('RESTOK BBM', classes='screen-title')
            yield Label('Jenis BBM:')
            yield FuelSelect(id='fuel')
            yield Label('Jumlah jerigen (1 jerigen = 35 L):')
            yield Input(placeholder='1', type='integer', id='jerigen')
            yield Button('Restok', variant='primary', id='submit')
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
        jerigen_input = self.query_one('#jerigen', Input)

        raw = jerigen_input.value.strip()
        if not raw:
            result_panel.show_error('Jumlah jerigen tidak boleh kosong.')
            return
        try:
            jerigen_qty = int(raw)
        except ValueError:
            result_panel.show_error('Jumlah jerigen harus berupa angka.')
            return
        if jerigen_qty < 1:
            result_panel.show_error('Jumlah jerigen harus >= 1.')
            return

        try:
            record = create_restock(fuel.fuel_type_id, jerigen_qty)
        except (InvalidFuelTypeError, ValueError, PertaminiError) as e:
            result_panel.show_error(str(e))
            return

        result_panel.show_success([
            'Restok berhasil!',
            f'BBM         : {record.fuel_name}',
            f'Jerigen     : {record.jerigen_qty} x 35L',
            f'Total liter : {record.total_liters} L',
            f'Total biaya : Rp{record.total_cost:,}',
        ])
        jerigen_input.value = ''
