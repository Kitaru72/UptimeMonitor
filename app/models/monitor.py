from datetime import datetime

from sqlalchemy import DateTime, true, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MonitorModel(Base):
    __tablename__ = "monitors"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True,))
    is_active: Mapped[bool] = mapped_column(
        default=True,
        server_default=true(),
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class MonitorSubscriptionModel(Base):
    __tablename__ = "monitor_subscriptions"

    __table_args__ = (
        UniqueConstraint("user_id", "monitor_id", name="uq_monitor_subscriptions_user_monitor"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_monitor_sub_user_id_users"
        )
    )
    monitor_id: Mapped[int] = mapped_column(
        ForeignKey(
            "monitors.id",
            name="fk_monitor_sub_monitor_id_monitors"
        )
    )
    is_active: Mapped[bool] = mapped_column(
        default=True,
        server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )