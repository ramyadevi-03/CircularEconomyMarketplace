-- Schema for Circular Economy Marketplace
-- Version 2 — with CHECK constraints, indexes, updated_at, and WAL-ready design

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    UNIQUE NOT NULL,
    email         TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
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

-- Auto-update updated_at whenever a product row is modified
CREATE TRIGGER IF NOT EXISTS trg_products_updated_at
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    UPDATE products SET updated_at = CURRENT_TIMESTAMP WHERE id = OLD.id;
END;

CREATE TABLE IF NOT EXISTS transactions (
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

-- ─── INDEXES ──────────────────────────────────────────────────────────────────
-- Speeds up the most common query patterns: filter + sort on the product grid

-- Primary product grid filters
CREATE INDEX IF NOT EXISTS idx_products_status   ON products(status);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_type     ON products(type);

-- User profile lookups (my listings, my transactions)
CREATE INDEX IF NOT EXISTS idx_products_user_id      ON products(user_id);
CREATE INDEX IF NOT EXISTS idx_transactions_buyer_id  ON transactions(buyer_id);
CREATE INDEX IF NOT EXISTS idx_transactions_seller_id ON transactions(seller_id);

-- Sorting by price or recency
CREATE INDEX IF NOT EXISTS idx_products_price      ON products(price);
CREATE INDEX IF NOT EXISTS idx_products_created_at ON products(created_at DESC);
