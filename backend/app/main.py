"""FastAPI application entrypoint for FactoryMind Enterprise Platform."""

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, check_db_health, engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.seed import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables, seed initial enterprise dataset, and ensure ML models exist."""
    settings.ensure_directories()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, train_ml=True)
        logger.info("FactoryMind startup complete (env=%s)", settings.APP_ENV)
    finally:
        db.close()
    yield
    logger.info("FactoryMind shutting down")


app = FastAPI(
    title="FactoryMind Enterprise API",
    description="Smart Manufacturing Management System with Real-Time Telemetry, QMS, Inventory, and Local Scikit-learn ML Intelligence.",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-Ms"] = str(duration_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health", tags=["System"])
def health_check():
    db = SessionLocal()
    try:
        db_ok = check_db_health(db)
    finally:
        db.close()
    return {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "connected" if db_ok else "unreachable",
    }


app.include_router(api_router)
