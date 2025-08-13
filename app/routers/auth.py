from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi import Header

from app.schemas import LoginRequest
from app.deps import require_api_version


router = APIRouter(tags=["Authentication"])


@router.post("/login", status_code=204)
def login(payload: LoginRequest, _api_version: str = Depends(require_api_version), response: Response = None):
    # Very simple fixed admin user: admin / env password
    import os
    admin_user = os.getenv("GM_User__Admin__Username", "admin")
    admin_pass = os.getenv("GM_User__Admin__Password", "admin")
    if payload.username != admin_user or payload.password != admin_pass:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Set a dummy session cookie to satisfy subsequent authenticated calls
    if response is not None:
        response.set_cookie(key="session", value="ok", httponly=True, samesite="lax")
    return None


@router.post("/logout", status_code=204)
def logout(_api_version: str = Depends(require_api_version), response: Response = None):
    if response is not None:
        response.delete_cookie("session")
    return None


