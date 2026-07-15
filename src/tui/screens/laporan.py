"""Screen Laporan — laporan harian & bulanan dalam tab."""

from __future__ import annotations

from datetime import date

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Input, Label, Static, TabbedContent, TabPane

from src.services.report import get_daily_report, get_monthly_report

from src.tui.screens.base import BaseScreen
from src.tui.widgets.result_panel import ResultPanel


def _parse_int(raw: str) -> int | None:
    """Mengubah string ke int, atau None jika gagal/kosong."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


class LaporanScreen(BaseScreen):
    """Laporan harian & bulanan. Dua tab dengan form tanggal masing-masing."""

    SCREEN_TITLE = 'Laporan'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('LAPORAN', classes='screen-title')
            with TabbedContent():
                with TabPane('Harian', id='tab-harian'):
                    yield Label('Tahun:')
                    yield Input(placeholder='2026', type='integer', id='h-tahun')
                    yield Label('Bulan (1-12):')
                    yield Input(placeholder='7', type='integer', id='h-bulan')
                    yield Label('Tanggal (1-31):')
                    yield Input(placeholder='15', type='integer', id='h-tanggal')
                    yield Button('Tampilkan', variant='primary', id='submit-harian')
                    yield Static(id='out-harian')
                with TabPane('Bulanan', id='tab-bulanan'):
                    yield Label('Tahun:')
                    yield Input(placeholder='2026', type='integer', id='b-tahun')
                    yield Label('Bulan (1-12):')
                    yield Input(placeholder='7', type='integer', id='b-bulan')
                    yield Button('Tampilkan', variant='primary', id='submit-bulanan')
                    yield Static(id='out-bulanan')
            yield Button('Kembali', id='back')
            yield ResultPanel(id='result')

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'submit-harian':
            self._submit_harian()
        elif event.button.id == 'submit-bulanan':
            self._submit_bulanan()

    def _submit_harian(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        result_panel.clear_result()
        tahun = _parse_int(self.query_one('#h-tahun', Input).value)
        bulan = _parse_int(self.query_one('#h-bulan', Input).value)
        tanggal = _parse_int(self.query_one('#h-tanggal', Input).value)

        if tahun is None or bulan is None or tanggal is None:
            result_panel.show_error('Tahun, bulan, dan tanggal wajib angka.')
            return
        try:
            tgl = date(tahun, bulan, tanggal)
        except ValueError:
            result_panel.show_error(
                f'Tanggal tidak valid: {tahun}-{bulan:02d}-{tanggal:02d}'
            )
            return

        try:
            report = get_daily_report(tgl)
        except Exception as e:  # noqa: BLE001 — tampilkan apa pun ke panel
            result_panel.show_error(str(e))
            return

        lines = [f'Laporan Tanggal: {tgl.isoformat()}', '=' * 40,
                 f'Jumlah Transaksi : {report.jumlah_transaksi}', '']
        for pf in report.per_fuel:
            lines.append(
                f'{pf.fuel_name:<10} Rp{pf.omzet:,}  {pf.liters:.2f}L  '
                f'modal Rp{pf.modal_terpakai:,.0f}'
            )
        lines.extend([
            '',
            f'Total Omzet   : Rp{report.total_omzet:,}',
            f'Laba Kotor    : Rp{report.laba_kotor:,.0f}',
            f'Total Biaya   : Rp{report.total_expenses:,}',
            f'LABA BERSIH   : Rp{report.laba_bersih:,.0f}',
        ])
        self.query_one('#out-harian', Static).update('\n'.join(lines))

    def _submit_bulanan(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        result_panel.clear_result()
        tahun = _parse_int(self.query_one('#b-tahun', Input).value)
        bulan = _parse_int(self.query_one('#b-bulan', Input).value)

        if tahun is None or bulan is None:
            result_panel.show_error('Tahun dan bulan wajib angka.')
            return
        if not 1 <= bulan <= 12:
            result_panel.show_error('Bulan harus 1-12.')
            return

        try:
            report = get_monthly_report(tahun, bulan)
        except Exception as e:  # noqa: BLE001 — tampilkan apa pun ke panel
            result_panel.show_error(str(e))
            return

        lines = [f'Laporan Bulan: {bulan:02d}/{tahun}', '=' * 40,
                 f'Jumlah Transaksi : {report.jumlah_transaksi}', '']
        for pf in report.per_fuel:
            lines.append(
                f'{pf.fuel_name:<10} Rp{pf.omzet:,}  {pf.liters:.2f}L  '
                f'modal Rp{pf.modal_terpakai:,.0f}'
            )
        lines.extend([
            '',
            f'Total Omzet    : Rp{report.total_omzet:,}',
            f'Laba Kotor     : Rp{report.laba_kotor:,.0f}',
            f'Total Biaya    : Rp{report.total_expenses:,}',
            f'LABA BERSIH    : Rp{report.laba_bersih:,.0f}',
            f'Rata Omzet/hari: Rp{report.rata_rata_omzet_harian:,.0f}',
            f'Total Restok   : {report.total_restok_liters:.0f}L',
            f'Biaya Restok   : Rp{report.total_restok_biaya:,}',
        ])
        self.query_one('#out-bulanan', Static).update('\n'.join(lines))
