from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header, Query, status, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app import models as db_models
from app import schemas


router = APIRouter(prefix="/agents", tags=["Agent"])


def require_api_version(api_version: str = Header(..., alias="api-version")):
    return api_version


@router.get("/", response_model=list[schemas.AgentResponse])
@router.get("", response_model=list[schemas.AgentResponse])
def list_agents(
    _api_version: str = Depends(require_api_version),
    Status: Optional[schemas.AgentStatus] = Query(None, alias="Status"),
    host_filter: Optional[str] = Query(None, alias="Host"),
    fqdn_filter: Optional[str] = Query(None, alias="Fqdn"),
    tag_filter: Optional[str] = Query(None, alias="Tag"),
    os_filter: Optional[str] = Query(None, alias="Os"),
    page: Optional[int] = Query(1, alias="Page", ge=1),
    size: Optional[int] = Query(100, alias="Size", ge=1, le=1000),
    response: Response = None,
    db: Session = Depends(get_db),
):
    query = db.query(db_models.Agent).filter(db_models.Agent.deleted_at.is_(None))
    if host_filter:
        query = query.filter(db_models.Agent.hostname.ilike(f"%{host_filter}%"))
    if fqdn_filter:
        query = query.filter(db_models.Agent.fqdn.ilike(f"%{fqdn_filter}%"))
    if os_filter:
        query = query.filter(db_models.Agent.operating_system == os_filter)
    if Status is not None:
        query = query.filter(db_models.Agent.is_healthy == (Status == schemas.AgentStatus.Healthy))
    # tag filter omitted (no tag model yet)

    total = query.count()
    items = query.offset(((page or 1) - 1) * (size or 100)).limit(size or 100).all()
    if response is not None:
        response.headers["Total-Count"] = str(total)
    return items


@router.post("/", response_model=schemas.AgentRegistrationResponse)
@router.post("", response_model=schemas.AgentRegistrationResponse)
def register_agent(
    payload: schemas.AgentRegistrationRequest,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    existing = db.query(db_models.Agent).filter(db_models.Agent.hostname == payload.hostname).first()
    if existing and existing.deleted_at is None:
        raise HTTPException(status_code=409, detail="Agent with hostname already exists")

    # For demo, derive fqdn as hostname; OS unknown; last_seen_at set to created_at by default
    agent = db_models.Agent(
        hostname=payload.hostname,
        fqdn=payload.hostname,
        operating_system=None,
        api_key_id=payload.api_key_id,
        is_healthy=True,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return schemas.AgentRegistrationResponse(instance_id=agent.id)


@router.post("/registration", response_model=schemas.AgentRegistrationResponse)
def register_agent_triggered(
    payload: schemas.AgentTriggeredRegistrationRequest,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    existing = db.query(db_models.Agent).filter(db_models.Agent.hostname == payload.hostname).first()
    if existing and existing.deleted_at is None:
        raise HTTPException(status_code=409, detail="Agent with hostname already exists")

    agent = db_models.Agent(
        hostname=payload.hostname,
        fqdn=payload.hostname,
        operating_system=None,
        api_key_id=None,
        is_healthy=True,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return schemas.AgentRegistrationResponse(instance_id=agent.id)


@router.get("/{id}", response_model=schemas.AgentResponse)
def get_agent(
    id: UUID,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    agent = (
        db.query(db_models.Agent)
        .filter(db_models.Agent.id == id, db_models.Agent.deleted_at.is_(None))
        .first()
    )
    if not agent:
        return JSONResponse(
            status_code=404, content={"code": "NotFound", "message": "Agent with given ID does not exist"}
        )
    return schemas.AgentResponse(
        id=agent.id,
        hostname=agent.hostname,
        fqdn=agent.fqdn,
        operating_system=agent.operating_system,
        created_at=agent.created_at,
        last_seen_at=agent.last_seen_at,
        is_healthy=agent.is_healthy,
        api_key_id=agent.api_key_id,
        tags=[],
    )


@router.get("/{instanceId}/settings/threshold", response_model=schemas.ThresholdConfigurationResponse, tags=["Threshold"])
def get_threshold_configuration(
    instanceId: UUID,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    agent = (
        db.query(db_models.Agent)
        .filter(db_models.Agent.id == instanceId, db_models.Agent.deleted_at.is_(None))
        .first()
    )
    if not agent:
        return JSONResponse(
            status_code=404, content={"code": "NotFound", "message": "Agent of provided identifier does not exist"}
        )

    # Static default config matching schema; can be persisted later
    return schemas.ThresholdConfigurationResponse(
        entropy_check=schemas.EntropyCheck(enabled=True),
        magic_number_check=schemas.MagicNumberCheck(enabled=True),
        yara_check=schemas.YaraCheck(enabled=True),
        number_of_buckets=10,
        points_limit=1000,
        writes_per_second=schemas.ThresholdLevel(high=100, medium=50, low=10),
        risk_weights=schemas.ThresholdLevel(high=100, medium=50, low=10),
    )


@router.put("/{instanceId}/settings/threshold", response_model=schemas.ThresholdConfigurationResponse, tags=["Threshold"])
def update_threshold_configuration(
    instanceId: UUID,
    payload: schemas.UpdateThresholdConfigurationRequest,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    agent = (
        db.query(db_models.Agent)
        .filter(db_models.Agent.id == instanceId, db_models.Agent.deleted_at.is_(None))
        .first()
    )
    if not agent:
        return JSONResponse(
            status_code=404, content={"code": "NotFound", "message": "Agent of provided identifier does not exist"}
        )

    # Echo back provided config for now
    return schemas.ThresholdConfigurationResponse(**payload.model_dump())


@router.delete("/{instanceId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent(
    instanceId: UUID,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    agent = db.query(db_models.Agent).filter(db_models.Agent.id == instanceId).first()
    if agent and agent.deleted_at is None:
        agent.deleted_at = func.now()  # type: ignore[name-defined]
        db.add(agent)
        db.commit()
    return None


@router.post("/{id}/status", response_model=schemas.AgentResponse, tags=["AgentHealthCheck"])
def update_agent_status(
    id: UUID,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    agent = db.query(db_models.Agent).filter(db_models.Agent.id == id, db_models.Agent.deleted_at.is_(None)).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    # For now just bump last_seen_at and keep healthy
    agent.last_seen_at = func.now()  # type: ignore[name-defined]
    agent.is_healthy = True
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


@router.post("/status", status_code=status.HTTP_204_NO_CONTENT, tags=["AgentHealthCheck"])
def post_agents_status(_api_version: str = Depends(require_api_version)):
    return None


@router.get("/{id}/metrics", response_model=schemas.MetricsResponse, tags=["AgentMetrics"])
def get_agent_metrics(
    id: UUID,
    _api_version: str = Depends(require_api_version),
    db: Session = Depends(get_db),
):
    # For now, return an empty metrics set if agent exists
    agent = db.query(db_models.Agent).filter(db_models.Agent.id == id, db_models.Agent.deleted_at.is_(None)).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return schemas.MetricsResponse(metrics=[])


