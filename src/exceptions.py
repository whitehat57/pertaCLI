"""Custom exceptions untuk kasus bisnis Pertamini CLI.

Menggunakan exception spesifik agar modul lain (menu, laporan) bisa
menangani error dengan tepat, bukan generic ValueError/Exception.
"""

from typing import Optional


class PertaminiError(Exception):
    """Base exception untuk semua error bisnis aplikasi."""
    pass


class InsufficientStockError(PertaminiError):
    """Dilempar ketika stok tidak mencukupi untuk transaksi.

    Attributes:
        fuel_name: Nama BBM yang stoknya tidak cukup.
        stock_liters: Stok yang tersedia (liter).
        requested_liters: Liter yang diminta (dikonversi dari nominal).
    """

    def __init__(self, fuel_name: str, stock_liters: float,
                 requested_liters: float) -> None:
        self.fuel_name = fuel_name
        self.stock_liters = stock_liters
        self.requested_liters = requested_liters
        super().__init__(
            f'Stok {fuel_name} tidak mencukupi! '
            f'Tersisa {stock_liters:.2f} L, '
            f'diminta {requested_liters:.2f} L.'
        )


class InvalidTransactionAmountError(PertaminiError):
    """Dilempar ketika nominal transaksi tidak valid (<=0 atau bukan angka)."""

    def __init__(self, message: str = 'Nominal transaksi tidak valid.') -> None:
        super().__init__(message)


class InvalidFuelTypeError(PertaminiError):
    """Dilempar ketika fuel_type_id tidak ditemukan atau tidak aktif."""

    def __init__(self, fuel_type_id: int,
                 message: Optional[str] = None) -> None:
        self.fuel_type_id = fuel_type_id
        if message is None:
            message = f'Jenis BBM dengan ID {fuel_type_id} tidak ditemukan.'
        super().__init__(message)


class InvalidPriceError(PertaminiError):
    """Dilempar ketika harga jual yang diinput tidak valid."""

    def __init__(self, message: str = 'Harga jual tidak valid.') -> None:
        super().__init__(message)


class InvalidCategoryError(PertaminiError):
    """Dilempar ketika category_id expense tidak ditemukan."""

    def __init__(self, category_id: int) -> None:
        self.category_id = category_id
        super().__init__(
            f'Kategori expense dengan ID {category_id} tidak ditemukan.'
        )


class MissingAdjustmentReasonError(PertaminiError):
    """Dilempar ketika alasan adjustment tidak diisi (kosong)."""

    def __init__(self) -> None:
        super().__init__('Alasan adjustment wajib diisi dan tidak boleh kosong.')


class ZeroAdjustmentError(PertaminiError):
    """Dilempar ketika nilai liter_correction adalah 0."""

    def __init__(self) -> None:
        super().__init__('Nilai koreksi stok tidak boleh 0.')


class NegativeStockResultError(PertaminiError):
    """Dilempar ketika operasi akan menyebabkan stok menjadi negatif.

    Attributes:
        fuel_name: Nama BBM yang stoknya akan menjadi negatif.
        stock_before: Stok sebelum operasi (liter).
        delta: Perubahan liter yang diminta (positif/negatif).
        stock_after: Hasil stok setelah operasi (akan negatif).
    """

    def __init__(self, fuel_name: str, stock_before: float,
                 delta: float, stock_after: float) -> None:
        self.fuel_name = fuel_name
        self.stock_before = stock_before
        self.delta = delta
        self.stock_after = stock_after
        super().__init__(
            f'Operasi pada "{fuel_name}" akan menyebabkan stok negatif '
            f'({stock_before:.2f} L {delta:+.2f} L = {stock_after:.2f} L). '
            f'Tidak diperbolehkan.'
        )