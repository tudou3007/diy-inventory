# Electronic Parts Inventory Manager (电子器件库存管理)

A personal electronic component inventory management tool built with Python + Flask.

## Features

- **Inbound**: Manual entry, JLCPCB order import, QR code scanning
- **Outbound**: Manual outbound, BOM one-click outbound
- **Warehouse Management**: Multiple warehouses for organizing components
- **Recycle Bin**: Soft-delete with restore option
- **BOM Compare**: Upload BOM files to check stock availability
- **CSV Export/Import**: Full inventory backup and restore
- **Filter & Search**: Filter by category, warehouse, keyword, footprint

## Quick Start

1. Install Python 3.12+
2. Install dependencies: `pip install flask openpyxl xlrd`
3. Run: `python launcher.py`
4. Open browser at `http://127.0.0.1:5000`

Or double-click `start.bat` on Windows.

## NAS Deployment

Change `config.py` database URL from SQLite to PostgreSQL for multi-user access.
