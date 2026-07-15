"""Panel hasil — menampilkan pesan sukses/error dengan gaya konsisten.

Dipakai semua layar form agar feedback ke user seragam: hijau untuk sukses,
merah untuk error. Bukan crash, bukan popup — panel inline yang mudah dibaca
di layar sempit Termux.
"""

from __future__ import annotations

from rich.text import Text
from textual.widgets import Static


class ResultPanel(Static):
    """Panel inline untuk menampilkan hasil operasi.

    State kosong secara default (tidak terlihat). Panggil `show_success`,
    `show_error`, atau `clear_result` untuk mengubah isinya.
    """

    DEFAULT_CSS = """
    ResultPanel {
        display: none;
        padding: 1 2;
        margin: 1 0;
        border: round $panel;
    }
    ResultPanel.-visible {
        display: block;
    }
    ResultPanel.-success {
        border: round $success;
        color: $text;
        background: $success 10%;
    }
    ResultPanel.-error {
        border: round $error;
        color: $text;
        background: $error 10%;
    }
    """

    def show_success(self, lines: list[str] | str) -> None:
        """Menampilkan pesan sukses (hijau).

        Args:
            lines: Satu string atau daftar baris untuk ditampilkan.
        """
        self._render_lines(lines, success=True)

    def show_error(self, message: str) -> None:
        """Menampilkan pesan error (merah).

        Args:
            message: Teks error yang akan ditampilkan.
        """
        self._render_lines([f'[ERROR] {message}'], success=False)

    def clear_result(self) -> None:
        """Menyembunyikan panel dan mengosongkan isinya."""
        self.remove_class('-visible', '-success', '-error')
        self.update('')

    def _render_lines(self, lines: list[str] | str, success: bool) -> None:
        """Merender baris teks ke panel dan mengatur kelas warna."""
        if isinstance(lines, str):
            lines = [lines]
        text = Text('\n'.join(lines))
        self.update(text)
        self.remove_class('-success', '-error')
        self.add_class('-visible')
        self.add_class('-success' if success else '-error')
