import sqlite3
import os

DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'marketplace.db')

def get_db_connection():
    """
    Returns a configured SQLite connection.
    - row_factory: enables dict-like column access (conn['column'])
    - foreign_keys: enforces referential integrity
    - journal_mode WAL: Write-Ahead Logging for concurrent reads without blocking writes
    - synchronous NORMAL: safe durability with WAL, faster than FULL
    - cache_size: 10 MB in-memory page cache to reduce disk I/O on repeated queries
    """
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys  = ON;")
    conn.execute("PRAGMA journal_mode  = WAL;")
    conn.execute("PRAGMA synchronous   = NORMAL;")
    conn.execute("PRAGMA cache_size    = -10240;")   # 10 MB page cache
    conn.execute("PRAGMA temp_store    = MEMORY;")   # temp tables in RAM

    return conn

def init_db():
    """
    Initialise the database from schema.sql.
    Safe to call on an existing DB — uses CREATE IF NOT EXISTS throughout.
    """
    conn = get_db_connection()
    schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
    with open(schema_path, 'r') as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print("Database initialized successfully.")

if __name__ == '__main__':
    init_db()
