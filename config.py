import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'inventory.db')}")

def get_db_path():
    if DATABASE_URL.startswith("sqlite:///"):
        return DATABASE_URL[len("sqlite:///"):]
    return os.path.join(BASE_DIR, "inventory.db")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
