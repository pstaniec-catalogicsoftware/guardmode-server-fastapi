from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app import models as db_models
from app import schemas

router = APIRouter(
    prefix="/users",
    tags=["users"]
)

@router.get("/", response_model=list[schemas.UserRead])
def get_users(db: Session = Depends(get_db)):
    users = db.query(db_models.User).all()
    return users

@router.post("/", response_model=schemas.UserRead, status_code=status.HTTP_201_CREATED)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    # Ensure unique username and email
    existing_by_username = (
        db.query(db_models.User).filter(db_models.User.username == user.username).first()
    )
    if existing_by_username:
        raise HTTPException(status_code=409, detail="Username already exists")

    existing_by_email = (
        db.query(db_models.User).filter(db_models.User.email == user.email).first()
    )
    if existing_by_email:
        raise HTTPException(status_code=409, detail="Email already exists")

    db_user = db_models.User(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user