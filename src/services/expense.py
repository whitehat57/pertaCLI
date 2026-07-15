"""Modul Expenses — pencatatan biaya operasional.

Kategori expense bersifat FIXED (di-seed dari Hari 1):
Listrik, Sewa, Maintenance, Ongkos, Lain-lain.

Tidak ada fungsi untuk menambah/mengedit kategori — ini final untuk MVP.
"""

import logging
from dataclasses import dataclass
from typing import List, Optional

from src.database.connection import connection_context
from src.exceptions import InvalidCategoryError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class ExpenseCategory:
    """Satu kategori expense.

    Attributes:
        id: Primary key.
        name: Nama kategori.
        description: Deskripsi kategori.
    """
    id: int
    name: str
    description: str


@dataclass
class ExpenseRecord:
    """Satu record biaya operasional.

    Attributes:
        id: Primary key.
        category_id: ID kategori expense.
        category_name: Nama kategori (denormalized).
        amount: Nominal biaya dalam Rupiah.
        description: Deskripsi biaya.
        created_at: Timestamp pencatatan.
    """
    id: int
    category_id: int
    category_name: str
    amount: int
    description: str
    created_at: str


# ---------------------------------------------------------------------------
# Public API — Kategori
# ---------------------------------------------------------------------------


def get_expense_categories() -> List[ExpenseCategory]:
    """Mengambil daftar semua kategori expense (fixed, dari seed Hari 1).

    Returns:
        List[ExpenseCategory] — 5 kategori: Listrik, Sewa, Maintenance,
        Ongkos, Lain-lain. Urutan berdasarkan id.

    Raises:
        sqlite3.Error: Jika gagal query database.
    """
    with connection_context() as conn:
        rows = conn.execute(
            'SELECT id, name, description FROM expense_categories ORDER BY id'
        ).fetchall()

    return [
        ExpenseCategory(id=row['id'], name=row['name'],
                        description=row['description'])
        for row in rows
    ]


# ---------------------------------------------------------------------------
# Public API — Create & Query
# ---------------------------------------------------------------------------


def create_expense(
    category_id: int,
    amount: int,
    description: str = '',
) -> ExpenseRecord:
    """Mencatat biaya operasional baru.

    Args:
        category_id: ID kategori expense (1-5, sesuai seed).
        amount: Nominal biaya dalam Rupiah (harus > 0).
        description: Deskripsi biaya (opsional, bisa string kosong).

    Returns:
        ExpenseRecord — record expense yang baru dibuat.

    Raises:
        InvalidCategoryError: Jika category_id tidak ditemukan.
        ValueError: Jika amount <= 0.
        sqlite3.Error: Jika gagal insert database.
    """
    _validate_amount(amount)

    with connection_context() as conn:
        # Validasi kategori
        cat_row = conn.execute(
            'SELECT id, name FROM expense_categories WHERE id = ?',
            (category_id,),
        ).fetchone()

        if cat_row is None:
            raise InvalidCategoryError(category_id)

        cursor = conn.execute(
            """
            INSERT INTO expenses (category_id, amount, description)
            VALUES (?, ?, ?)
            """,
            (category_id, amount, description),
        )
        new_id = cursor.lastrowid

        inserted = conn.execute(
            """
            SELECT id, category_id, amount, description, created_at
            FROM expenses WHERE id = ?
            """,
            (new_id,),
        ).fetchone()

    record = ExpenseRecord(
        id=inserted['id'],
        category_id=inserted['category_id'],
        category_name=cat_row['name'],
        amount=inserted['amount'],
        description=inserted['description'],
        created_at=inserted['created_at'],
    )

    logger.info(
        'Expense #%d: %s Rp%d (%s)',
        record.id, record.category_name, record.amount, record.description,
    )

    return record


def get_expense_history(
    category_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[ExpenseRecord]:
    """Mengambil riwayat expenses, diurutkan dari terbaru.

    Args:
        category_id: Filter berdasarkan kategori (None = semua).
        limit: Maksimal jumlah record (default 100).
        offset: Lompatan record untuk pagination (default 0).

    Returns:
        List[ExpenseRecord] — riwayat expense, kosong jika belum ada data.

    Raises:
        ValueError: Jika limit/offset tidak valid.
        InvalidCategoryError: Jika category_id tidak ditemukan.
        sqlite3.Error: Jika gagal query database.
    """
    if limit <= 0:
        raise ValueError(f'limit harus > 0, tetapi diberikan {limit}.')
    if offset < 0:
        raise ValueError(f'offset harus >= 0, tetapi diberikan {offset}.')

    where_clause = ''
    params: List = []

    if category_id is not None:
        with connection_context() as conn:
            cat_row = conn.execute(
                'SELECT id FROM expense_categories WHERE id = ?',
                (category_id,),
            ).fetchone()
        if cat_row is None:
            raise InvalidCategoryError(category_id)
        where_clause = 'WHERE e.category_id = ?'
        params.append(category_id)

    params.extend([limit, offset])

    query = f"""
        SELECT
            e.id,
            e.category_id,
            ec.name AS category_name,
            e.amount,
            e.description,
            e.created_at
        FROM expenses e
        JOIN expense_categories ec ON ec.id = e.category_id
        {where_clause}
        ORDER BY e.created_at DESC
        LIMIT ? OFFSET ?
    """

    with connection_context() as conn:
        rows = conn.execute(query, params).fetchall()

    return [
        ExpenseRecord(
            id=row['id'],
            category_id=row['category_id'],
            category_name=row['category_name'],
            amount=row['amount'],
            description=row['description'],
            created_at=row['created_at'],
        )
        for row in rows
    ]


# ---------------------------------------------------------------------------
# Validasi
# ---------------------------------------------------------------------------


def _validate_amount(amount: int) -> None:
    """Memvalidasi nominal expense.

    Args:
        amount: Nominal yang akan divalidasi.

    Raises:
        ValueError: Jika amount bukan integer positif.
    """
    if not isinstance(amount, int):
        raise ValueError(
            f'Nominal harus berupa bilangan bulat, tetapi diberikan '
            f'"{type(amount).__name__}".'
        )
    if amount <= 0:
        raise ValueError(
            f'Nominal harus > 0, tetapi diberikan {amount}.'
        )