from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.core.config import settings
from app.core.database import get_db

from pydantic import BaseModel
from sqlalchemy.future import select
from app.models.user import User
from app.models.budget import Budget
from app.models.transaction import Transaction

import asyncio
import logging
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

DEV_PASSWORD_HASH = "dev-placeholder-password-hash"

# Import API routers
from app.api.v1.transactions import router as transaction_router
from app.api.v1.ml import router as ml_router
from app.api.v1.ai_chat import router as chat_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router

logger = logging.getLogger(__name__)

app = FastAPI(title=settings.PROJECT_NAME)

# Enable CORS for our Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(transaction_router)
app.include_router(ml_router)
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

    # Check PostgreSQL connectivity
    try:
        await asyncio.wait_for(
            db.execute(text("SELECT 1")),
            timeout=3.0
        )
        database_status = "connected"

    except Exception:
        logger.warning("PostgreSQL health check failed")

    # Check Redis connectivity
    try:
        async with Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=2,
            socket_timeout=2
        ) as redis_client:
            await asyncio.wait_for(
                redis_client.ping(),
                timeout=3.0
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
            "redis": redis_status
        }
    )

    
class UserCreate(BaseModel):
    email: str

# Temporary endpoint to create test users for development purposes. In production, this would be handled by a proper Auth service.
@app.post("/api/test-user", status_code=201)
async def create_test_user(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    # Check if user already exists
    result = await db.execute(select(User).where(User.email == payload.email))
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        return {"message": "User already exists", "user_id": existing_user.id}
        
    new_user = User(email=payload.email, hashed_password=DEV_PASSWORD_HASH)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return {"message": "Test user created successfully", "user_id": new_user.id}