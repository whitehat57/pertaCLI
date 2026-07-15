"""Screen Catat Biaya Operasional — mencatat expense per kategori."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label, RadioButton, RadioSet

from src.exceptions import InvalidCategoryError, PertaminiError
from src.services.expense import create_expense, get_expense_categories

from src.tui.screens.base import BaseScreen
from src.tui.widgets.result_panel import ResultPanel


class ExpenseScreen(BaseScreen):
    """Form biaya operasional: pilih kategori, nominal, keterangan opsional."""

    SCREEN_TITLE = 'Biaya Operasional'

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Ambil kategori sekali saat screen dibuat (fixed dari seed).
        self._categories = get_expense_categories()

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('CATAT BIAYA OPERASIONAL', classes='screen-title')
            yield Label('Kategori:')
            yield RadioSet(
                *[
                    RadioButton(
                        f'{cat.name} — {cat.description}',
                        value=(i == 0),
                        id=f'cat-{cat.id}',
                    )
                    for i, cat in enumerate(self._categories)
                ],
                id='category',
            )
            yield Label('Nominal Rupiah:')
            yield Input(placeholder='50000', type='integer', id='amount')
            yield Label('Keterangan (opsional):')
            yield Input(placeholder='(boleh kosong)', id='description')
            yield Button('Simpan Biaya', variant='primary', id='submit')
            yield Button('Kembali', id='back')
            yield ResultPanel(id='result')

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'submit':
            self._submit()

    def _selected_category_id(self) -> int | None:
        """Mengembalikan category_id yang dipilih, atau None jika tak ada."""
        radio = self.query_one('#category', RadioSet)
        index = radio.pressed_index
        if index is None or index < 0:
            return None
        return self._categories[index].id

    def _submit(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        amount_input = self.query_one('#amount', Input)
        description_input = self.query_one('#description', Input)

        category_id = self._selected_category_id()
        if category_id is None:
            result_panel.show_error('Kategori belum dipilih.')
            return

        raw = amount_input.value.strip()
        if not raw:
            result_panel.show_error('Nominal tidak boleh kosong.')
            return
        try:
            amount = int(raw)
        except ValueError:
            result_panel.show_error('Nominal harus berupa angka.')
            return
        if amount < 1:
            result_panel.show_error('Nominal harus >= 1.')
            return

        try:
            record = create_expense(
                category_id, amount, description_input.value.strip()
            )
        except (InvalidCategoryError, ValueError, PertaminiError) as e:
            result_panel.show_error(str(e))
            return

        result_panel.show_success([
            'Biaya tercatat!',
            f'Kategori   : {record.category_name}',
            f'Nominal    : Rp{record.amount:,}',
            f'Keterangan : {record.description or "(tidak ada)"}',
        ])
        amount_input.value = ''
        description_input.value = ''
