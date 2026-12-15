from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import CORS_ORIGINS
from .database import Base, engine, get_db
from .routers import auth, rank, results
from .services import scoring_client


def _add_missing_columns():
    """create_all tidak menambah kolom ke tabel yang sudah ada. Tambahkan yang baru agar
    database lama tetap bisa dipakai tanpa dihapus. (Untuk jangka panjang, pakai Alembic.)"""
    insp = inspect(engine)
    if "cv_results" in insp.get_table_names():
        columns = {c["name"] for c in insp.get_columns("cv_results")}
        if "extra" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE cv_results ADD COLUMN extra JSON"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # buat tabel kalau belum ada
    _add_missing_columns()
    yield


app = FastAPI(title="Takoyaki CV Screening Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Frontend membaca pesan error dari field "message", bukan "detail" bawaan FastAPI.
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse({"message": exc.detail}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"message": "Data yang dikirim tidak valid."}, status_code=422)


app.include_router(auth.router)
app.include_router(results.router)
app.include_router(rank.router)


@app.get("/healthz")
def healthz():
    # Ringan: hanya memastikan server hidup (dipakai pengecekan otomatis hosting)
    return {"status": "ok"}


@app.get("/health")
async def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))  # cek database
    try:
        scoring = await scoring_client.health()  # cek API scoring (model)
    except scoring_client.ScoringError as exc:
        raise HTTPException(503, str(exc))
    return {**scoring, "database": "ok"}
