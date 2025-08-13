import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/postgres",
)


engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_admin_user():
    from app.models import User
    from passlib.context import CryptContext

    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    admin_username = "admin"
    admin_email = "admin@example.com"
    admin_password = "Catalogic@123"

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == admin_username).first()
        if not existing:
            user = User(
                username=admin_username,
                email=admin_email,
                full_name="Administrator",
                password_hash=pwd_context.hash(admin_password),
            )
            db.add(user)
            db.commit()
    finally:
        db.close()


