import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from apps.api.core.db import Base


class ImpactRepository(Base):
    """A git repository Blast Radius analyses (public GitHub, one row per
    tenant + URL). Independent of agents/eval suites by design: Blast Radius
    is a standalone product and shares only tenancy with the eval platform."""

    __tablename__ = "impact_repositories"
    __table_args__ = (UniqueConstraint("tenant_id", "url", name="uq_impact_repositories_tenant_url"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    url: Mapped[str] = mapped_column(String, nullable=False)
    owner: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    last_analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ImpactAnalysis(Base):
    """One change analysed: a pull request or a base..head commit range.

    The full report is an immutable JSONB snapshot (schema_version inside):
    it is always read whole, never queried by inner field, and must keep
    describing the change exactly as it was analysed even after the
    repository moves on. The headline numbers (risk score/level, counts)
    are lifted into columns so lists and filters stay cheap.
    """

    __tablename__ = "impact_analyses"
    __table_args__ = (
        CheckConstraint("status IN ('pending','running','completed','failed')", name="ck_impact_analyses_status"),
        CheckConstraint("mode IN ('pull_request','range')", name="ck_impact_analyses_mode"),
        CheckConstraint(
            "risk_level IS NULL OR risk_level IN ('low','medium','high','critical')",
            name="ck_impact_analyses_risk_level",
        ),
        Index("ix_impact_analyses_tenant_created", "tenant_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("impact_repositories.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String, nullable=False)
    pr_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    base_ref: Mapped[str | None] = mapped_column(String, nullable=True)
    head_ref: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="pending")
    triggered_by: Mapped[str] = mapped_column(String, nullable=False, server_default="manual")

    title: Mapped[str | None] = mapped_column(String, nullable=True)
    author: Mapped[str | None] = mapped_column(String, nullable=True)
    pr_url: Mapped[str | None] = mapped_column(String, nullable=True)
    base_sha: Mapped[str | None] = mapped_column(String, nullable=True)
    head_sha: Mapped[str | None] = mapped_column(String, nullable=True)

    risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String, nullable=True)
    files_changed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    affected_files: Mapped[int | None] = mapped_column(Integer, nullable=True)
    missing_cochanges: Mapped[int | None] = mapped_column(Integer, nullable=True)
    report: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
