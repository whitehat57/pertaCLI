"""Modul Update Harga Jual — mengubah harga jual BBM.

HANYA mengubah kolom `sell_price` di tabel `fuel_types`.
TIDAK menyentuh tabel `transactions` — data historis tetap aman
karena setiap transaksi sudah menyimpan snapshot `price_per_liter`.
"""

import logging
from typing import Optional

from src.database.connection import connection_context
from src.exceptions import InvalidFuelTypeError, InvalidPriceError

logger = logging.getLogger(__name__)


def update_fuel_price(fuel_type_id: int, new_price: float) -> str:
    """Mengupdate harga jual per liter untuk jenis BBM tertentu.

    Fungsi ini HANYA mengubah fuel_types.sell_price untuk transaksi
    BARU ke depannya. Transaksi LAMA tidak terpengaruh karena sudah
    memiliki snapshot price_per_liter masing-masing.

    Args:
        fuel_type_id: ID fuel_types (Solar=1, Pertalite=2).
        new_price: Harga jual baru per liter (harus > 0).

    Returns:
        str — pesan konfirmasi: "Harga {nama} berhasil diupdate dari
        Rp{lama}/L menjadi Rp{baru}/L".

    Raises:
        InvalidFuelTypeError: Jika fuel_type_id tidak ditemukan/tidak aktif.
        InvalidPriceError: Jika new_price <= 0 atau bukan angka valid.
        sqlite3.Error: Jika gagal update database.
    """
    _validate_new_price(new_price)

    with connection_context() as conn:
        # Ambil data lama
        fuel_row = conn.execute(
            'SELECT id, name, sell_price, is_active '
            'FROM fuel_types WHERE id = ?',
            (fuel_type_id,),
        ).fetchone()

        if fuel_row is None:
            raise InvalidFuelTypeError(fuel_type_id)

        if not fuel_row['is_active']:
            raise InvalidFuelTypeError(
                fuel_type_id,
                f'BBM "{fuel_row["name"]}" (id={fuel_type_id}) sudah tidak '
                f'aktif dan tidak bisa diupdate harganya.'
            )

        old_price = float(fuel_row['sell_price'])
        fuel_name = fuel_row['name']

        # Update harga
        conn.execute(
            'UPDATE fuel_types SET sell_price = ? WHERE id = ?',
            (new_price, fuel_type_id),
        )

    logger.info(
        'Harga %s diupdate: Rp%.0f/L -> Rp%.0f/L',
        fuel_name, old_price, new_price,
    )

    return (
        f'Harga {fuel_name} berhasil diupdate dari '
        f'Rp{old_price:,.0f}/L menjadi Rp{new_price:,.0f}/L.'
    )


def _validate_new_price(price: float) -> None:
    """Memvalidasi harga jual baru.

    Args:
        price: Harga jual yang akan divalidasi.

    Raises:
        InvalidPriceError: Jika price <= 0 atau bukan angka.
    """
    if not isinstance(price, (int, float)):
        raise InvalidPriceError(
            f'Harga harus berupa angka, tetapi diberikan '
            f'"{type(price).__name__}".'
        )
    if price <= 0:
        raise InvalidPriceError(
            f'Harga harus > 0, tetapi diberikan {price}.'
        )