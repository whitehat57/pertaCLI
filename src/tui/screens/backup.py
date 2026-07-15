"""Screen Backup Database — jalankan backup & lihat daftar backup."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Label, ListItem, ListView

from src.services.backup import backup_database, list_backups

from src.tui.screens.base import BaseScreen
from src.tui.widgets.result_panel import ResultPanel


class BackupScreen(BaseScreen):
    """Backup database + tampilkan daftar file backup yang ada."""

    SCREEN_TITLE = 'Backup Database'

    def compose(self) -> ComposeResult:
        with Vertical(classes='form'):
            yield Label('BACKUP DATABASE', classes='screen-title')
            yield Button('Backup Sekarang', variant='primary', id='submit')
            yield Button('Kembali', id='back')
            yield ResultPanel(id='result')
            yield Label('Daftar Backup:', classes='section-title')
            yield ListView(id='backup-list')

    def on_mount(self) -> None:
        self._refresh_list()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == 'back':
            self.action_go_back()
        elif event.button.id == 'submit':
            self._submit()

    def _submit(self) -> None:
        result_panel = self.query_one('#result', ResultPanel)
        try:
            result = backup_database()
        except Exception as e:  # backup_database sendiri tidak melempar, tapi jaga-jaga
            result_panel.show_error(str(e))
            return

        if result.success:
            result_panel.show_success(['Backup berhasil!', result.message])
            self._refresh_list()
        else:
            result_panel.show_error(result.message)

    def _refresh_list(self) -> None:
        list_view = self.query_one('#backup-list', ListView)
        list_view.clear()
        files = list_backups()
        if not files:
            list_view.append(ListItem(Label('(belum ada backup)')))
            return
        for name in files:
            list_view.append(ListItem(Label(name)))
