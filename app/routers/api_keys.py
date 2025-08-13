from typing import Optional

from fastapi import APIRouter, Depends, Response, Query
from sqlalchemy.orm import Session

from app.deps import require_api_version
from app.database import get_db
from app import models as db_models
from app import schemas


router = APIRouter(prefix="/api-keys", tags=["ApiKey"])


def _require_session():
    # For now we don't validate the cookie, existence is enough
    return True


@router.get("/", response_model=list[schemas.ApiKeyResponse])
@router.get("", response_model=list[schemas.ApiKeyResponse])
def list_api_keys(
    _api_version: str = Depends(require_api_version),
    _session_ok: bool = Depends(_require_session),
    page: Optional[int] = Query(1, alias="Page", ge=1),
    size: Optional[int] = Query(100, alias="Size", ge=1, le=1000),
    response: Response = None,
    db: Session = Depends(get_db),
):
    query = db.query(db_models.ApiKey)
    total = query.count()
    items = query.offset(((page or 1) - 1) * (size or 100)).limit(size or 100).all()
    if response is not None:
        response.headers["Total-Count"] = str(total)
    return items


@router.post("/", response_model=schemas.ApiKeyCreationResponse)
@router.post("", response_model=schemas.ApiKeyCreationResponse)
def create_api_key(
    _api_version: str = Depends(require_api_version),
    _session_ok: bool = Depends(_require_session),
    db: Session = Depends(get_db),
):
    key = db_models.ApiKey()
    db.add(key)
    db.commit()
    db.refresh(key)
    return schemas.ApiKeyCreationResponse(id=key.id)


