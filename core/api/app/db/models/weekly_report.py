"""A frozen editorial report per UTC week, with no visitor/session identifiers."""

from datetime import date

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class WeeklyReport(Base):
    __tablename__ = "weekly_reports"

    week_start: Mapped[date] = mapped_column(primary_key=True)
    report: Mapped[dict] = mapped_column(JSONType, nullable=False)
