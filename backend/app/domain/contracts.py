from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl


class ArtifactType(StrEnum):
    message = "message"
    url = "url"
    email = "email"
    screenshot = "screenshot"
    audio = "audio"
    document = "document"
    transaction = "transaction"


class EntityType(StrEnum):
    person = "person"
    account = "account"
    phone = "phone"
    email = "email"
    domain = "domain"
    wallet = "wallet"
    organization = "organization"
    device = "device"


class IncidentStatus(StrEnum):
    open = "open"
    investigating = "investigating"
    resolved = "resolved"
    dismissed = "dismissed"


class ContractBase(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)


class Artifact(ContractBase):
    type: ArtifactType
    source: str = Field(min_length=1)
    content: str | None = None
    uri: HttpUrl | None = None
    sha256: str | None = Field(default=None, min_length=64, max_length=64)


class Observation(ContractBase):
    artifact_id: UUID
    kind: str = Field(min_length=1)
    value: str = Field(min_length=1)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    extractor: str = Field(default="unknown", min_length=1)


class Entity(ContractBase):
    type: EntityType
    canonical_value: str = Field(min_length=1)
    aliases: list[str] = Field(default_factory=list)
    risk_tags: list[str] = Field(default_factory=list)


class RiskAssessment(ContractBase):
    subject_id: UUID
    score: float = Field(ge=0.0, le=1.0)
    level: str = Field(pattern="^(low|medium|high|critical)$")
    reasons: list[str] = Field(default_factory=list)
    model: str = Field(default="rule-based-baseline", min_length=1)


class Incident(ContractBase):
    title: str = Field(min_length=1)
    status: IncidentStatus = IncidentStatus.open
    artifact_ids: list[UUID] = Field(default_factory=list)
    entity_ids: list[UUID] = Field(default_factory=list)
    assessment_ids: list[UUID] = Field(default_factory=list)


class Campaign(ContractBase):
    name: str = Field(min_length=1)
    incident_ids: list[UUID] = Field(default_factory=list)
    entity_ids: list[UUID] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
