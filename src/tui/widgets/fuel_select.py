"""Widget pemilih jenis BBM (Solar / Pertalite).

Membungkus pilihan fuel_type_id yang berulang di banyak layar (transaksi,
restok, adjustment). Menggunakan RadioSet agar jelas & mudah di-tap di Termux.
"""

from __future__ import annotations

from textual.widgets import RadioButton, RadioSet


class FuelSelect(RadioSet):
    """Pemilih BBM. `fuel_type_id` mengembalikan 1 (Solar) atau 2 (Pertalite).

    Nilai default: Solar (index 0).
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(
            RadioButton('Solar', value=True, id='fuel-solar'),
            RadioButton('Pertalite', id='fuel-pertalite'),
            *args,
            **kwargs,
        )

    @property
    def fuel_type_id(self) -> int:
        """Mengembalikan fuel_type_id sesuai pilihan (Solar=1, Pertalite=2)."""
        # pressed_index: 0 = Solar, 1 = Pertalite. Petakan ke id database 1/2.
        return (self.pressed_index or 0) + 1
