from datetime import datetime
from typing import Optional
from enum import Enum
from uuid import UUID

try:  # Prefer Pydantic v2 imports
    from pydantic import BaseModel, EmailStr, ConfigDict  # type: ignore
    PYDANTIC_V2 = True
except Exception:  # Pydantic v1 fallback
    from pydantic import BaseModel, EmailStr  # type: ignore
    PYDANTIC_V2 = False


class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    pass


class UserRead(UserBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    if PYDANTIC_V2:
        model_config = ConfigDict(from_attributes=True)  # type: ignore[name-defined]
    else:
        class Config:  # type: ignore[no-redef]
            orm_mode = True


# Agents
class AgentRegistrationRequest(BaseModel):
    hostname: str
    api_key_id: UUID
    server_hostname: str
    registration_token: str


class AgentRegistrationResponse(BaseModel):
    instance_id: UUID


class AgentTriggeredRegistrationRequest(BaseModel):
    hostname: str
    registration_token: str


class TagResponse(BaseModel):
    remote_id: UUID
    tag: Optional[str] = None
    created_at: datetime


class AgentResponse(BaseModel):
    id: UUID
    hostname: str
    fqdn: str
    operating_system: Optional[str] = None
    created_at: datetime
    last_seen_at: datetime
    is_healthy: bool
    api_key_id: Optional[UUID] = None
    tags: Optional[list[TagResponse]] = None

    if PYDANTIC_V2:
        model_config = ConfigDict(from_attributes=True)
    else:
        class Config:  # type: ignore[no-redef]
            orm_mode = True


class AgentStatus(str, Enum):
    Healthy = "Healthy"
    Unhealthy = "Unhealthy"


class MetricDetailResponse(BaseModel):
    description: str
    value: str
    timestamp: datetime


class MetricResponse(BaseModel):
    type: str
    unit: Optional[str] = None
    help: Optional[str] = None
    metric_details: list[MetricDetailResponse]


class MetricsResponse(BaseModel):
    metrics: list[MetricResponse]


class LoginRequest(BaseModel):
    username: str
    password: str


class ApiKeyCreationResponse(BaseModel):
    id: UUID


class ApiKeyResponse(BaseModel):
    id: UUID
    created_at: datetime
    last_used_at: Optional[datetime] = None


class UserResponse(BaseModel):
    id: UUID
    username: Optional[str] = None


# Threshold schemas
class ThresholdLevel(BaseModel):
    high: int
    medium: int
    low: int


class EntropyCheck(BaseModel):
    enabled: bool


class MagicNumberCheck(BaseModel):
    enabled: bool


class YaraCheck(BaseModel):
    enabled: bool


class ThresholdConfigurationResponse(BaseModel):
    entropy_check: EntropyCheck
    magic_number_check: MagicNumberCheck
    yara_check: YaraCheck
    number_of_buckets: int
    points_limit: int
    writes_per_second: ThresholdLevel
    risk_weights: ThresholdLevel


class UpdateThresholdConfigurationRequest(BaseModel):
    entropy_check: EntropyCheck
    magic_number_check: MagicNumberCheck
    yara_check: YaraCheck
    number_of_buckets: int
    points_limit: int
    writes_per_second: ThresholdLevel
    risk_weights: ThresholdLevel


