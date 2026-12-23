"""Admin authentication: login + current admin profile."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_admin
from ..models import User
from ..rate_limit import rate_limit
from ..schemas import AdminLogin, AdminOut, TokenOut
from ..security import DUMMY_PASSWORD_HASH, create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=TokenOut,
    dependencies=[Depends(rate_limit("login", "RATE_LIMIT_LOGIN_PER_MINUTE"))],
)
def login(payload: AdminLogin, db: Session = Depends(get_db)) -> TokenOut:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))

    # Always run a password hash verification to keep response timing similar
    # whether or not the email exists.
    stored_hash = user.hashed_password if user is not None else DUMMY_PASSWORD_HASH
    password_ok = verify_password(payload.password, stored_hash)

    if user is None or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is inactive")
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenOut(access_token=token, admin=AdminOut.model_validate(user))


@router.get("/me", response_model=AdminOut)
def me(admin: User = Depends(get_current_admin)) -> AdminOut:
    return AdminOut.model_validate(admin)
