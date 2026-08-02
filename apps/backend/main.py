"""ShortLink backend — a tiny URL shortener API.

Endpoints:
  POST /shorten   -> tạo mã ngắn cho một URL dài
  GET  /{code}    -> tra Redis -> Postgres -> HTTP 302 redirect
  GET  /healthz   -> liveness (nhẹ, K8s liveness probe)
  GET  /readyz    -> readiness (kiểm tra Postgres + Redis)
  GET  /metrics   -> số liệu Prometheus (do instrumentator thêm vào)
"""
import os
import random
import string
import time
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, HttpUrl
from sqlalchemy import String, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

# ---- config (đọc từ env, có default cho chạy tay ở local) --------------------
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://shortlink:shortlink@localhost:5432/shortlink",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
CACHE_TTL = 3600  # giây

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
rdb = redis.from_url(REDIS_URL, decode_responses=True)

ALPHABET = string.ascii_letters + string.digits


def gen_code(n: int = 6) -> str:
    return "".join(random.choices(ALPHABET, k=n))


# ---- database model ----------------------------------------------------------
class Base(DeclarativeBase):
    pass


class Link(Base):
    __tablename__ = "links"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    target: Mapped[str] = mapped_column(String(2048))


# ---- lifespan: chờ DB sẵn sàng rồi tạo bảng ---------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    last_err = None
    for attempt in range(15):
        try:
            Base.metadata.create_all(engine)
            last_err = None
            break
        except Exception as err:  # DB có thể chưa kịp lên khi container start
            last_err = err
            time.sleep(2)
    if last_err is not None:
        raise last_err
    yield


app = FastAPI(title="ShortLink", version="0.1.0", lifespan=lifespan)

# CORS mở cho dev (gọi backend trực tiếp từ trình duyệt vẫn chạy)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus: tự thêm endpoint /metrics
Instrumentator().instrument(app).expose(app)


# ---- schemas -----------------------------------------------------------------
class ShortenRequest(BaseModel):
    url: HttpUrl


class ShortenResponse(BaseModel):
    code: str
    short_url: str


# ---- routes ------------------------------------------------------------------
@app.get("/healthz")
def healthz():
    """Liveness: chỉ báo process còn sống. Giữ nhẹ, không đụng dependency."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    """Readiness: sẵn sàng nhận traffic chưa? Kiểm tra Postgres + Redis."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        rdb.ping()
    except Exception as err:
        raise HTTPException(status_code=503, detail=f"not ready: {err}")
    return {"status": "ready"}


@app.post("/shorten", response_model=ShortenResponse)
def shorten(req: ShortenRequest):
    target = str(req.url)
    with Session(engine) as session:
        for _ in range(5):  # thử vài lần phòng khi trùng mã
            code = gen_code()
            if session.get(Link, code) is None:
                session.add(Link(code=code, target=target))
                session.commit()
                rdb.set(code, target, ex=CACHE_TTL)
                return ShortenResponse(code=code, short_url=f"{BASE_URL}/{code}")
    raise HTTPException(status_code=500, detail="could not generate a unique code")


# QUAN TRỌNG: route bắt-tất-cả này phải nằm CUỐI cùng, sau các route tường minh
# (/healthz, /readyz, /metrics, /shorten) — nếu không nó sẽ nuốt hết.
@app.get("/{code}")
def resolve(code: str):
    target = rdb.get(code)  # cache trước
    if target is None:
        with Session(engine) as session:
            link = session.get(Link, code)
            if link is None:
                raise HTTPException(status_code=404, detail="short link not found")
            target = link.target
            rdb.set(code, target, ex=CACHE_TTL)  # nạp lại cache
    return RedirectResponse(url=target, status_code=302)
