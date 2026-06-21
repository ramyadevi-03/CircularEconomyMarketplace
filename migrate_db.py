"""
migrate_db.py — Database Migration: v1 → v2
============================================
Safely upgrades the existing marketplace.db to schema v2 without data loss.

Changes applied:
  1. WAL journal mode (better concurrency)
  2. Recreate `products` table with CHECK constraints and `updated_at` column
  3. Recreate `transactions` table with CHECK constraints and ON DELETE CASCADE
  4. Create updated_at auto-update trigger on products
  5. Create 8 performance indexes
"""

import sqlite3
import os
import shutil
import datetime

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'marketplace.db')
BACKUP_PATH   = os.path.join(os.path.dirname(__file__),
    f'marketplace_backup_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.db')


def run_migration():
    # ── Backup first ────────────────────────────────────────────────────────
    if os.path.exists(DATABASE_PATH):
        shutil.copy2(DATABASE_PATH, BACKUP_PATH)
        print(f"[backup]  Created: {os.path.basename(BACKUP_PATH)}")
    else:
        print("[info]    No existing database found — fresh install, running schema.sql instead.")
        from db import init_db
        init_db()
        return

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = OFF;")   # must be OFF during table recreation

    try:
        # ── 1. WAL mode ─────────────────────────────────────────────────────
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous  = NORMAL;")  # safe + fast with WAL
        print("[migrate] WAL journal mode enabled")

        # ── 2. Recreate products with constraints + updated_at ───────────────
        conn.executescript("""
            BEGIN;

            CREATE TABLE products_new (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                name        TEXT    NOT NULL,
                description TEXT    NOT NULL,
                category    TEXT    NOT NULL
                            CHECK(category IN ('Electronics','Books','Clothing','Furniture','Sports','Home & Kitchen','Others')),
                condition   TEXT    NOT NULL
                            CHECK(condition IN ('New','Like New','Good','Fair','Poor')),
                price       REAL    DEFAULT 0.0
                            CHECK(price >= 0),
                status      TEXT    DEFAULT 'available'
                            CHECK(status IN ('available','sold','claimed')),
                type        TEXT    NOT NULL
                            CHECK(type IN ('sale','donation')),
                image_url   TEXT,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            INSERT INTO products_new
                (id, user_id, name, description, category, condition, price,
                 status, type, image_url, created_at, updated_at)
            SELECT
                id, user_id, name, description,
                CASE
                    WHEN category IN ('Electronics','Books','Clothing','Furniture',
                                      'Sports','Home & Kitchen','Others') THEN category
                    ELSE 'Others'
                END,
                CASE
                    WHEN condition IN ('New','Like New','Good','Fair','Poor') THEN condition
                    ELSE 'Good'
                END,
                ABS(price),
                CASE
                    WHEN status IN ('available','sold','claimed') THEN status
                    ELSE 'available'
                END,
                CASE
                    WHEN type IN ('sale','donation') THEN type
                    ELSE 'sale'
                END,
                image_url,
                created_at,
                created_at  -- seed updated_at with created_at for existing rows
            FROM products;

            DROP TABLE products;
            ALTER TABLE products_new RENAME TO products;

            COMMIT;
        """)
        print("[migrate] products table rebuilt with CHECK constraints + updated_at")

        # ── 3. Recreate transactions with constraints ────────────────────────
        conn.executescript("""
            BEGIN;

            CREATE TABLE transactions_new (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id       INTEGER NOT NULL,
                buyer_id         INTEGER NOT NULL,
                seller_id        INTEGER NOT NULL,
                transaction_type TEXT    NOT NULL
                                 CHECK(transaction_type IN ('purchase','donation')),
                price            REAL    DEFAULT 0.0
                                 CHECK(price >= 0),
                created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(product_id)  REFERENCES products(id)  ON DELETE CASCADE,
                FOREIGN KEY(buyer_id)    REFERENCES users(id)      ON DELETE CASCADE,
                FOREIGN KEY(seller_id)   REFERENCES users(id)      ON DELETE CASCADE
            );

            INSERT INTO transactions_new
                (id, product_id, buyer_id, seller_id, transaction_type, price, created_at)
            SELECT
                id, product_id, buyer_id, seller_id,
                CASE
                    WHEN transaction_type IN ('purchase','donation') THEN transaction_type
                    ELSE 'purchase'
                END,
                ABS(price),
                created_at
            FROM transactions;

            DROP TABLE transactions;
            ALTER TABLE transactions_new RENAME TO transactions;

            COMMIT;
        """)
        print("[migrate] transactions table rebuilt with CHECK constraints")

        # ── 4. updated_at trigger ────────────────────────────────────────────
        conn.execute("DROP TRIGGER IF EXISTS trg_products_updated_at;")
        conn.execute("""
            CREATE TRIGGER trg_products_updated_at
            AFTER UPDATE ON products
            FOR EACH ROW
            BEGIN
                UPDATE products SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
            END;
        """)
        conn.commit()
        print("[migrate] updated_at trigger created on products")

        # ── 5. Indexes ───────────────────────────────────────────────────────
        indexes = [
            ("idx_products_status",       "products(status)"),
            ("idx_products_category",     "products(category)"),
            ("idx_products_type",         "products(type)"),
            ("idx_products_user_id",      "products(user_id)"),
            ("idx_products_price",        "products(price)"),
            ("idx_products_created_at",   "products(created_at DESC)"),
            ("idx_transactions_buyer_id",  "transactions(buyer_id)"),
            ("idx_transactions_seller_id", "transactions(seller_id)"),
        ]
        for name, cols in indexes:
            conn.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {cols};")
        conn.commit()
        print(f"[migrate] {len(indexes)} indexes created")

        # ── 6. Re-enable foreign keys and verify integrity ───────────────────
        conn.execute("PRAGMA foreign_keys = ON;")
        result = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if result:
            print(f"[warning] Foreign key violations found: {len(result)} rows")
            for row in result:
                print(f"          {dict(row)}")
        else:
            print("[verify]  Foreign key integrity check: PASSED")

        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        print(f"[verify]  Integrity check: {integrity}")

    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] Migration failed: {e}")
        print(f"        Your original database is safe at: {BACKUP_PATH}")
        raise
    finally:
        conn.close()

    print("\n[done]    Migration v1 -> v2 completed successfully!")
    print(f"          Backup retained at: {os.path.basename(BACKUP_PATH)}")


if __name__ == '__main__':
    run_migration()
