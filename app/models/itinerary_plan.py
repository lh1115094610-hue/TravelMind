"""行程清单表

存结构化的行程 JSON，前端点"行程清单已生成，点击查看"时来这里取
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, JSON, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import Base


class ItineraryPlan(Base):
    """行程清单表"""

    __tablename__ = "itinerary_plans"

    plan_id: Mapped[str] = mapped_column(String(36), primary_key=True, index=True)

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversation.id", ondelete="CASCADE"),
        index=True,
    )

    plan_data: Mapped[dict] = mapped_column(JSON)

    status: Mapped[int] = mapped_column(default=1)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
