"""SQLite database helper that seeds products from data/products.csv."""

from __future__ import annotations

import csv
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    DATA_DIR = DATA_DIR / "MurahMurihMart" / "data"
    CSV_PATH = BASE_DIR / "data" / "products.csv"
    DB_PATH = DATA_DIR / "store.db"
else:
    DATA_DIR = BASE_DIR / "data"
    CSV_PATH = DATA_DIR / "products.csv"
    DB_PATH = DATA_DIR / "store.db"


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with dict-like row access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(force_reseed: bool = False) -> None:
    """Create tables and synchronize product data when the CSV row count changes."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Dataset CSV tidak ditemukan: {CSV_PATH}")

    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        source_count = sum(1 for _ in csv.DictReader(f))

    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                nama TEXT NOT NULL,
                kategori TEXT NOT NULL,
                subkategori TEXT NOT NULL,
                brand TEXT NOT NULL,
                ukuran TEXT NOT NULL,
                harga INTEGER NOT NULL,
                stok INTEGER NOT NULL,
                deskripsi TEXT NOT NULL,
                tags TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL UNIQUE,
                qty INTEGER NOT NULL DEFAULT 1,
                is_ai_substitution INTEGER NOT NULL DEFAULT 0,
                substituted_from_name TEXT DEFAULT '',
                similarity_score REAL DEFAULT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );
            """
        )

        existing_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if force_reseed or existing_count != source_count:
            seed_from_csv(conn)


def seed_from_csv(conn: sqlite3.Connection) -> int:
    """Load products from CSV into the products table."""
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Dataset CSV tidak ditemukan: {CSV_PATH}")

    rows: list[tuple[Any, ...]] = []
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                (
                    int(row["id"]),
                    row["nama"].strip(),
                    row["kategori"].strip(),
                    row["subkategori"].strip(),
                    row["brand"].strip(),
                    row["ukuran"].strip(),
                    int(row["harga"]),
                    int(row["stok"]),
                    row["deskripsi"].strip(),
                    row["tags"].strip(),
                )
            )

    conn.executemany(
        """
        INSERT INTO products (id, nama, kategori, subkategori, brand, ukuran, harga, stok, deskripsi, tags)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nama = excluded.nama,
            kategori = excluded.kategori,
            subkategori = excluded.subkategori,
            brand = excluded.brand,
            ukuran = excluded.ukuran,
            harga = excluded.harga,
            stok = excluded.stok,
            deskripsi = excluded.deskripsi,
            tags = excluded.tags
        """,
        rows,
    )
    product_ids = [row[0] for row in rows]
    if product_ids:
        placeholders = ",".join("?" for _ in product_ids)
        conn.execute(f"DELETE FROM products WHERE id NOT IN ({placeholders})", product_ids)
    else:
        conn.execute("DELETE FROM products")
    conn.commit()
    return len(rows)


def fetch_all_products(
    query: str = "",
    category: str = "",
    out_of_stock_only: bool = False,
) -> list[dict[str, Any]]:
    """Return products filtered by search text, category, and stock flag."""
    sql = "SELECT * FROM products WHERE 1=1"
    params: list[Any] = []

    if query:
        like = f"%{query.strip()}%"
        sql += " AND (nama LIKE ? OR brand LIKE ? OR kategori LIKE ? OR subkategori LIKE ? OR tags LIKE ?)"
        params.extend([like, like, like, like, like])

    if category and category.lower() != "semua":
        sql += " AND kategori = ?"
        params.append(category.strip())

    if out_of_stock_only:
        sql += " AND stok = 0"

    sql += " ORDER BY kategori ASC, subkategori ASC, stok ASC, harga ASC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def fetch_categories() -> list[dict[str, Any]]:
    """Return categories with total and out-of-stock counts."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                kategori,
                COUNT(*) AS total,
                SUM(CASE WHEN stok = 0 THEN 1 ELSE 0 END) AS habis
            FROM products
            GROUP BY kategori
            ORDER BY kategori ASC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def fetch_product_by_id(product_id: int) -> dict[str, Any] | None:
    """Return a single product dictionary by ID."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    return dict(row) if row else None


def fetch_cart() -> dict[str, Any]:
    """Return all cart items joined with product info and summary totals."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id AS item_id,
                c.product_id,
                c.qty,
                c.is_ai_substitution,
                c.substituted_from_name,
                c.similarity_score,
                p.nama,
                p.kategori,
                p.subkategori,
                p.brand,
                p.ukuran,
                p.harga,
                p.stok
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            ORDER BY c.id DESC
            """
        ).fetchall()

    items: list[dict[str, Any]] = []
    total_qty = 0
    total_price = 0
    ai_sub_count = 0

    for row in rows:
        item = dict(row)
        item["is_ai_substitution"] = bool(item["is_ai_substitution"])
        item["subtotal"] = item["harga"] * item["qty"]
        total_qty += item["qty"]
        total_price += item["subtotal"]
        if item["is_ai_substitution"]:
            ai_sub_count += 1
        items.append(item)

    return {
        "items": items,
        "total_qty": total_qty,
        "total_price": total_price,
        "ai_substitution_count": ai_sub_count,
    }


def add_to_cart(
    product_id: int,
    qty: int = 1,
    is_ai_substitution: bool = False,
    substituted_from_name: str = "",
    similarity_score: float | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """Add an in-stock product to the cart with stock validation."""
    if qty < 1:
        return False, "Jumlah harus minimal 1.", fetch_cart()

    product = fetch_product_by_id(product_id)
    if not product:
        return False, "Produk tidak ditemukan.", fetch_cart()
    if product["stok"] <= 0:
        return False, "Produk sedang stok habis. Gunakan rekomendasi AI untuk mencari pengganti.", fetch_cart()

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, qty, is_ai_substitution, substituted_from_name, similarity_score FROM cart_items WHERE product_id = ?",
            (product_id,),
        ).fetchone()

        if existing:
            new_qty = min(existing["qty"] + qty, product["stok"])
            if new_qty == existing["qty"] and existing["qty"] >= product["stok"]:
                return False, f"Stok maksimal untuk {product['nama']} adalah {product['stok']}.", fetch_cart()
            keep_ai = 1 if (existing["is_ai_substitution"] or is_ai_substitution) else 0
            keep_from = substituted_from_name or existing["substituted_from_name"] or ""
            keep_score = similarity_score if similarity_score is not None else existing["similarity_score"]
            conn.execute(
                """
                UPDATE cart_items
                SET qty = ?, is_ai_substitution = ?, substituted_from_name = ?, similarity_score = ?
                WHERE id = ?
                """,
                (new_qty, keep_ai, keep_from, keep_score, existing["id"]),
            )
        else:
            capped_qty = min(qty, product["stok"])
            conn.execute(
                """
                INSERT INTO cart_items (product_id, qty, is_ai_substitution, substituted_from_name, similarity_score)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    capped_qty,
                    1 if is_ai_substitution else 0,
                    substituted_from_name,
                    similarity_score,
                ),
            )
        conn.commit()

    return True, f"{product['nama']} ditambahkan ke keranjang.", fetch_cart()


def update_cart_item_qty(item_id: int, qty: int) -> tuple[bool, str, dict[str, Any]]:
    """Update cart item quantity or delete if qty <= 0."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT c.id, p.nama, p.stok
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            WHERE c.id = ?
            """,
            (item_id,),
        ).fetchone()
        if not row:
            return False, "Item keranjang tidak ditemukan.", fetch_cart()

        if qty <= 0:
            conn.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
            conn.commit()
            return True, f"{row['nama']} dihapus dari keranjang.", fetch_cart()

        if qty > row["stok"]:
            return False, f"Stok {row['nama']} tersisa {row['stok']}.", fetch_cart()

        conn.execute("UPDATE cart_items SET qty = ? WHERE id = ?", (qty, item_id))
        conn.commit()

    return True, "Jumlah keranjang diperbarui.", fetch_cart()


def delete_cart_item(item_id: int) -> tuple[bool, str, dict[str, Any]]:
    """Delete one item from cart."""
    with get_connection() as conn:
        conn.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
        conn.commit()
    return True, "Item dihapus dari keranjang.", fetch_cart()


def clear_cart() -> dict[str, Any]:
    """Remove all items from cart."""
    with get_connection() as conn:
        conn.execute("DELETE FROM cart_items")
        conn.commit()
    return fetch_cart()
