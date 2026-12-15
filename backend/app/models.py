from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def now():
    # Disimpan sebagai UTC tanpa zona (kompatibel SQLite dan PostgreSQL)
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class CVResult(Base):
    """Satu CV yang sudah dianalisis. Tiap baris milik satu user."""

    __tablename__ = "cv_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    file: Mapped[str] = mapped_column(String(255))  # nama file asli
    stored_path: Mapped[str] = mapped_column(String(500), default="")  # lokasi file di server

    nama: Mapped[str] = mapped_column(String(255), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    telepon: Mapped[str] = mapped_column(String(100), default="")
    kota: Mapped[str] = mapped_column(String(100), default="")
    lokasi_kategori: Mapped[str] = mapped_column(String(100), default="")

    label: Mapped[str] = mapped_column(String(20))  # cocok | cukup | kurang | ERROR
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_cocok: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_cukup: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_kurang: Mapped[float | None] = mapped_column(Float, nullable=True)

    features: Mapped[dict] = mapped_column(JSON, default=dict)  # 15 fitur model
    source: Mapped[str] = mapped_column(String(50), default="")
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str] = mapped_column(Text, default="")
    method: Mapped[str] = mapped_column(String(10), default="rules")
    # rincian bacaan CV dan pemakaian LLM: {"detail": {...}, "usage": {...}}
    extra: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)


class OwnerCriteria(Base):
    """Kriteria penilaian milik satu user (untuk endpoint /rank)."""

    __tablename__ = "owner_criteria"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
