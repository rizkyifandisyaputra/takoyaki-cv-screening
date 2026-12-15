from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import DATABASE_URL

if DATABASE_URL.startswith("sqlite"):
    engine_options = {"connect_args": {"check_same_thread": False}}
else:
    # PostgreSQL (misalnya Supabase): cek koneksi sebelum dipakai, dan matikan
    # prepared statement supaya juga aman lewat connection pooler.
    engine_options = {"pool_pre_ping": True, "connect_args": {"prepare_threshold": None}}

engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
