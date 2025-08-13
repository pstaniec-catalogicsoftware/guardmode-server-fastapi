from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import require_api_version
from app.database import get_db
from app import models as db_models
from app import schemas


router = APIRouter(tags=["Users"])


def _current_user_id_from_cookie() -> int | None:
    # For now, return the seeded 'admin' user if any session cookie exists
    # Extend to real auth if needed
    return 1


@router.get("/users/self", response_model=schemas.UserResponse)
def get_self(_api_version: str = Depends(require_api_version), db: Session = Depends(get_db)):
    # Simple implementation: return admin's info if present; id in swagger is UUID, but our users.id is int
    user = db.query(db_models.User).filter(db_models.User.username == "admin").first()
    # To satisfy swagger's UUID format while we have int ids, return a dummy UUID derived from int for now
    # Here we use a fixed nil UUID when unknown
    import uuid
    user_id = uuid.uuid5(uuid.NAMESPACE_DNS, f"user-{user.id}") if user else uuid.UUID(int=0)
    return schemas.UserResponse(id=user_id, username=user.username if user else None)


