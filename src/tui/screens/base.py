"""BaseScreen — screen dasar dengan navigasi kembali yang konsisten.

Semua screen fitur mewarisi ini agar punya perilaku seragam: Escape / tombol
"Kembali" untuk balik ke dashboard, dan judul di atas.
"""

from __future__ import annotations

from textual.binding import Binding
from textual.screen import Screen


class BaseScreen(Screen):
    """Screen dasar untuk semua fitur.

    Subclass wajib mengisi atribut `SCREEN_TITLE` dan meng-override `compose`.
    """

    SCREEN_TITLE = 'Pertamini'

    BINDINGS = [
        Binding('escape', 'go_back', 'Kembali'),
    ]

    def action_go_back(self) -> None:
        """Kembali ke screen sebelumnya (dashboard)."""
        self.app.pop_screen()
