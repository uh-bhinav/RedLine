import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from apps.api.services.impact.gitio import InvalidRefError, validate_ref
from apps.api.services.impact.repo_source import RepoSourceError, parse_github_url


class ImpactAnalysisCreate(BaseModel):
    """Analyse a pull request (pr_number) OR a commit range (base_ref + head_ref)."""

    repo_url: str = Field(examples=["https://github.com/pallets/flask"])
    pr_number: int | None = Field(default=None, ge=1, le=10_000_000)
    base_ref: str | None = Field(default=None, examples=["main"])
    head_ref: str | None = Field(default=None, examples=["feature/my-change"])
    triggered_by: Literal["manual", "ci", "api"] = "manual"

    @field_validator("repo_url")
    @classmethod
    def _url(cls, v: str) -> str:
        try:
            return parse_github_url(v).url
        except RepoSourceError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("base_ref", "head_ref")
    @classmethod
    def _ref(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        try:
            return validate_ref(v)
        except InvalidRefError as exc:
            raise ValueError(str(exc)) from exc

    @model_validator(mode="after")
    def _one_mode(self):
        has_range = self.base_ref is not None or self.head_ref is not None
        if self.pr_number is not None and has_range:
            raise ValueError("give either pr_number or base_ref/head_ref, not both")
        if self.pr_number is None and not (self.base_ref and self.head_ref):
            raise ValueError("give pr_number, or both base_ref and head_ref")
        return self


class ImpactAnalysisSummary(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    repo: str  # owner/name
    repo_url: str
    mode: str
    pr_number: int | None
    base_ref: str | None
    head_ref: str | None
    status: str
    triggered_by: str
    title: str | None
    author: str | None
    pr_url: str | None
    base_sha: str | None
    head_sha: str | None
    risk_score: int | None
    risk_level: str | None
    files_changed: int | None
    affected_files: int | None
    missing_cochanges: int | None
    error: str | None
    duration_ms: int | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ImpactAnalysisDetail(ImpactAnalysisSummary):
    report: dict[str, Any] | None


class ImpactMarkdownResponse(BaseModel):
    markdown: str


class ImpactRepositoryResponse(BaseModel):
    id: uuid.UUID
    url: str
    repo: str
    analyses: int
    last_analyzed_at: datetime | None
    created_at: datetime
