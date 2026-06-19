import sqlite3
import os
from datetime import datetime
from config import get_db_path

DB_PATH = get_db_path()

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    conn = get_connection()
    # 创建表
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS components (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lcsc_part_no TEXT DEFAULT NULL,
            name TEXT NOT NULL,
            status TEXT DEFAULT 'active',
            warehouse_id INTEGER DEFAULT NULL,
            category TEXT DEFAULT '',
            sub_category TEXT DEFAULT '',
            footprint TEXT DEFAULT '',
            manufacturer TEXT DEFAULT '',
            manufacturer_part_no TEXT DEFAULT '',
            value TEXT DEFAULT '',
            specifications TEXT DEFAULT '',
            quantity INTEGER DEFAULT 0,
            location TEXT DEFAULT '',
            remark TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS inbound_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            component_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            source TEXT DEFAULT 'manual',
            order_no TEXT DEFAULT '',
            unit_price REAL DEFAULT 0,
            total_amount REAL DEFAULT 0,
            inbound_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            remark TEXT DEFAULT '',
            FOREIGN KEY (component_id) REFERENCES components(id)
        );

        CREATE TABLE IF NOT EXISTS outbound_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            component_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            purpose TEXT DEFAULT 'manual',
            bom_file TEXT DEFAULT '',
            project_name TEXT DEFAULT '',
            outbound_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            remark TEXT DEFAULT '',
            FOREIGN KEY (component_id) REFERENCES components(id)
        );

        CREATE INDEX IF NOT EXISTS idx_components_lcsc ON components(lcsc_part_no);
        CREATE INDEX IF NOT EXISTS idx_inbound_component ON inbound_records(component_id);
        CREATE INDEX IF NOT EXISTS idx_outbound_component ON outbound_records(component_id);
        CREATE TABLE IF NOT EXISTS warehouses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    # 迁移：添加 status 列（如果不存在）
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(components)").fetchall()]
    if "status" not in cols:
        conn.execute("ALTER TABLE components ADD COLUMN status TEXT DEFAULT 'active'")
        conn.commit()
        print("[migrate] Added 'status' column to components")
    if "warehouse_id" not in cols:
        conn.execute("ALTER TABLE components ADD COLUMN warehouse_id INTEGER DEFAULT NULL")
        conn.commit()
        print("[migrate] Added 'warehouse_id' column to components")
    conn.close()
    print(f"[init] Database ready at {DB_PATH}")

if __name__ == "__main__":
    init_db()
