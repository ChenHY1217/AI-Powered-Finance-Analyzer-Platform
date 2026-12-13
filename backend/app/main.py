import asyncio
import logging

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from redis.asyncio import Redis

from app.core.config import settings
from app.core.database import get_db

from app.api.v1.transactions import router as transaction_router
from app.api.v1.ai_chat import router as chat_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router

from sqlalchemy.orm import configure_mappers
import app.models

configure_mappers()

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    docs_url="/docs" if settings.ENABLE_API_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if settings.ENABLE_API_DOCS else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(transaction_router)
app.include_router(chat_router)
app.include_router(analytics_router)
app.include_router(auth_router)


# Liveness probe
@app.get("/api/health/live")
async def liveness_check():
    return {"status": "alive"}


# Readiness probe
@app.get("/api/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    database_status = "disconnected"
    redis_status = "disconnected"

    try:
        await asyncio.wait_for(
            db.execute(text("SELECT 1")),
            timeout=3.0,
        )
        database_status = "connected"

    except Exception:
        logger.warning("PostgreSQL health check failed")

    try:
        async with Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=2,
            socket_timeout=2,
        ) as redis_client:
            await asyncio.wait_for(
                redis_client.ping(),
                timeout=3.0,
            )

        redis_status = "connected"

    except Exception:
        logger.warning("Redis health check failed")

    healthy = (
        database_status == "connected"
        and redis_status == "connected"
    )

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "healthy" if healthy else "unhealthy",
            "database": database_status,
            "redis": redis_status,
        },
    )
