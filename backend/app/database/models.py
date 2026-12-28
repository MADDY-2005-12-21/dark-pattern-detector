from datetime import datetime, timezone

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String, Text, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow():
    return datetime.now(timezone.utc)


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(String(2048))
    domain: Mapped[str] = mapped_column(String(255), index=True)
    title: Mapped[str] = mapped_column(String(512), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    verdict: Mapped[str] = mapped_column(String(32), index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    modules_not_applicable: Mapped[list] = mapped_column(JSON, default=list)
    visual: Mapped[dict] = mapped_column(JSON, default=dict)  # YOLO output (components only)
    screenshot_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    annotated_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    dom_counts: Mapped[dict] = mapped_column(JSON, default=dict)

    observations = relationship("Observation", cascade="all, delete-orphan", back_populates="analysis")
    timer_events = relationship("TimerEvent", cascade="all, delete-orphan", back_populates="analysis")
    results = relationship("DetectionResult", cascade="all, delete-orphan", back_populates="analysis")
    feedback = relationship("Feedback", cascade="all, delete-orphan", back_populates="analysis")


class Observation(Base):
    __tablename__ = "observations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # timer|offer|charge|total|cart_option|cart_addition|subscription|popup|reload
    key: Mapped[str] = mapped_column(String(255), default="")
    t_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)  # epoch ms from the browser
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    analysis = relationship("Analysis", back_populates="observations")
    __table_args__ = (Index("ix_obs_analysis_kind", "analysis_id", "kind"),)


class TimerEvent(Base):
    __tablename__ = "timer_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    timer_key: Mapped[str] = mapped_column(String(255))
    event_type: Mapped[str] = mapped_column(String(48))
    t_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    analysis = relationship("Analysis", back_populates="timer_events")


class DetectionResult(Base):
    __tablename__ = "detection_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    verdict: Mapped[str] = mapped_column(String(32), index=True)
    evidence_strength: Mapped[str] = mapped_column(String(16))  # none|low|moderate|high
    explanation: Mapped[str] = mapped_column(Text, default="")
    element: Mapped[str | None] = mapped_column(String(512), nullable=True)
    t_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    analysis = relationship("Analysis", back_populates="results")
    evidence = relationship("Evidence", cascade="all, delete-orphan", back_populates="result")


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("detection_results.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(48))
    description: Mapped[str] = mapped_column(Text)
    t_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    element: Mapped[str | None] = mapped_column(String(512), nullable=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    result = relationship("DetectionResult", back_populates="evidence")


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    result_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agrees: Mapped[bool] = mapped_column(Boolean)
    suggested_verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    analysis = relationship("Analysis", back_populates="feedback")
