from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import ForeignKey, DateTime
from datetime import datetime
from app.database import Base


class SessionModel(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="CASCADE"
        )
    )
    token_hash: Mapped[str] = mapped_column(unique=True, nullable=False)
    token_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)