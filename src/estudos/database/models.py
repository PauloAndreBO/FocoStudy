"""SQLAlchemy models: Topic (current SM-2 state) and Review (history)."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from estudos.core.sm2 import (
    INITIAL_EASINESS_FACTOR,
    MAX_QUALITY,
    MIN_EASINESS_FACTOR,
    MIN_QUALITY,
)


class Base(DeclarativeBase):
    pass


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (
        CheckConstraint("repetitions >= 0", name="ck_topics_repetitions"),
        CheckConstraint(
            f"easiness_factor >= {MIN_EASINESS_FACTOR}",
            name="ck_topics_easiness_factor",
        ),
        CheckConstraint("interval_days >= 0", name="ck_topics_interval_days"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str | None] = mapped_column(String(100))
    created_on: Mapped[date]
    repetitions: Mapped[int] = mapped_column(default=0)
    easiness_factor: Mapped[float] = mapped_column(default=INITIAL_EASINESS_FACTOR)
    interval_days: Mapped[int] = mapped_column(default=0)
    next_review_on: Mapped[date] = mapped_column(index=True)

    reviews: Mapped[list["Review"]] = relationship(
        back_populates="topic",
        cascade="all, delete-orphan",
        order_by="Review.id",
    )


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint(
            f"quality BETWEEN {MIN_QUALITY} AND {MAX_QUALITY}",
            name="ck_reviews_quality_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    reviewed_on: Mapped[date]
    quality: Mapped[int]
    ef_after: Mapped[float]
    interval_after: Mapped[int]

    topic: Mapped["Topic"] = relationship(back_populates="reviews")
