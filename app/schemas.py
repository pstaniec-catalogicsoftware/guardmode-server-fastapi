from datetime import datetime
from typing import Optional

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


