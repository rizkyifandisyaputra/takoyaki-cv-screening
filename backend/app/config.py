import os

from dotenv import load_dotenv

load_dotenv()


def _db_url(url: str) -> str:
    # Supabase memberi "postgresql://..."; SQLAlchemy butuh driver psycopg di depannya.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = _db_url(os.getenv("DATABASE_URL", "sqlite:///./takoyaki.db"))
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-ganti-di-produksi")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "12"))
CORS_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
SCORING_API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8001").rstrip("/")
SCORING_TIMEOUT = float(os.getenv("SCORING_TIMEOUT", "300"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_FILES = int(os.getenv("MAX_FILES_PER_REQUEST", "20"))

# Kalau dua nilai ini diisi, file CV disimpan di Supabase Storage (bukan di disk server).
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "cv-files")
