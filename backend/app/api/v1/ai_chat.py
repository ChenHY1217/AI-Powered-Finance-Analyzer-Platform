# backend/app/api/v1/ai_chat.py
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.services.ai_agent import ai_agent_service
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/chat", tags=["AI Copilot"])

class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[Turn] = Field(default_factory=list, max_length=6)
    timezone: str = Field(default="UTC", max_length=100)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, name: str) -> str:
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("Unknown time zone") from error
        return name

class ChatResponse(BaseModel):
    response: str

@router.post("/", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def chat_with_copilot(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        agent_reply = await ai_agent_service.chat_with_agent(
            current_user.id, payload.message, db, payload.history, payload.timezone
        )
        return ChatResponse(response=agent_reply)
    except Exception as exc:
        logger.warning(
            "AI assistant request failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=502,
            detail="The AI assistant is temporarily unavailable."
        ) from None
