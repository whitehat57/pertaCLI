"""Screen Koreksi Stok (Adjustment) — koreksi manual stok BBM."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label

from src.exceptions import (
    InvalidFuelTypeError,
    MissingAdjustmentReasonError,
    NegativeStockResultError,
    ZeroAdjustmentError,
    PertaminiError,
)
from src.services.adjustment import create_stock_adjustment
from src.services.stock import get_current_stock

from src.tui.screens.base import BaseScreen
from src.tui.widgets.fuel_select import FuelSelect
from src.tui.widgets.result_panel import ResultPanel


class AdjustmentScreen(BaseScreen):
    """Form koreksi stok: pilih BBM, koreksi liter (bisa negatif), alasan wajib."""

    SCREEN_TITLE = 'Koreksi Stok'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('KOREKSI STOK (ADJUSTMENT)', classes='screen-title')
            yield Label(
                'Positif menambah stok, negatif mengurangi. Contoh: 5 atau -3'
            )
            yield Label('Jenis BBM:')
            yield FuelSelect(id='fuel')
            yield Label('Koreksi liter (bisa negatif):')
            yield Input(placeholder='-3.0', type='number', id='correction')
            yield Label('Alasan koreksi (WAJIB):')
            yield Input(placeholder='mis. penguapan / selisih fisik', id='reason')
            yield Button('Simpan Koreksi', variant='primary', id='submit')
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
        correction_input = self.query_one('#correction', Input)
        reason_input = self.query_one('#reason', Input)

        raw = correction_input.value.strip()
        if not raw:
            result_panel.show_error('Koreksi liter tidak boleh kosong.')
            return
        try:
            correction = float(raw)
        except ValueError:
            result_panel.show_error('Koreksi liter harus berupa angka.')
            return

        reason = reason_input.value.strip()
        if not reason:
            result_panel.show_error('Alasan koreksi wajib diisi.')
            return

        try:
            record = create_stock_adjustment(fuel.fuel_type_id, correction, reason)
        except (
            InvalidFuelTypeError,
            MissingAdjustmentReasonError,
            ZeroAdjustmentError,
            NegativeStockResultError,
            PertaminiError,
        ) as e:
            result_panel.show_error(str(e))
            return

        result_panel.show_success([
            'Adjustment berhasil!',
            f'BBM          : {record.fuel_name}',
            f'Koreksi      : {record.liter_correction:+.1f} L',
            f'Stok sebelum : {record.stock_before:.2f} L',
            f'Stok setelah : {record.stock_after:.2f} L',
            f'Alasan       : {record.reason}',
        ])
        correction_input.value = ''
        reason_input.value = ''
